import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, select, text, update
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_today
from app.core.passwords import password_problem
from app.models import AuditLog, Consent, EmailToken, Patient, User
from app.schemas.auth import RegisterRequest
from app.services.registration import register_patient
from tests.conftest import TEST_DATABASE_URL

URL = "/api/v1/auth/register"
FORM = {
    "email": "Nadia@Example.com",
    "password": "canot-violet-sur-la-riviere",
    "first_name": " Nadia ",
    "last_name": "Fictive",
    "date_of_birth": "1988-04-12",
    "phone": "(514) 555-0142",
    "accept_privacy_policy": True,
}


def token_from(email) -> str:
    return re.search(r"#jeton=(\S+)", email.body).group(1)


def test_registration_creates_an_unverified_patient(api, session, outbox):
    response = api.post(URL, json=FORM)

    assert response.status_code == 202
    user = session.scalars(select(User)).one()
    assert (user.email, user.role, user.language) == ("nadia@example.com", "patient", "fr")
    assert user.email_verified_at is None
    assert user.password_hash.startswith("$argon2id$")
    patient = session.scalars(select(Patient)).one()
    assert (patient.first_name, patient.phone) == ("Nadia", "5145550142")
    assert [email.to for email in outbox] == ["nadia@example.com"]
    assert session.scalars(select(AuditLog.action)).all() == ["account.create"]


def test_consent_keeps_its_version_and_time(api, session):
    api.post(URL, json=FORM | {"accept_electronic_communications": True})

    consents = session.scalars(select(Consent)).all()
    assert {c.type for c in consents} == {"privacy_policy", "electronic_communications"}
    assert all(c.version and c.granted_at for c in consents)


def test_electronic_communications_stay_optional(api, session):
    api.post(URL, json=FORM)

    assert session.scalars(select(Consent.type)).all() == ["privacy_policy"]


@pytest.mark.parametrize(
    "change",
    [
        {"accept_privacy_policy": False},
        {"role": "admin"},
        {"email": "pas-une-adresse"},
        {"phone": "12345"},
        {"first_name": "   "},
        {"first_name": "Nadia\0"},
        {"first_name": "Na\u202edia"},
        {"first_name": "<script>alert(1)</script>"},
        {"last_name": "12345"},
        {"last_name": "x" * 101},
        {"phone": "5145550142" + " " * 100},
        {"accept_privacy_policy": 1},
        {"accept_electronic_communications": "yes"},
        {"date_of_birth": 864000000},
        {"language": "de"},
        {"password": "trop-court"},
        {"password": "aaaaaaaaaaaaaaaa"},
        {"password": "Password1234"},
        {"password": "nadia-en-vacances"},
        {"password": "x1y2z" * 30},
        {"date_of_birth": str(clinic_today() - timedelta(days=365 * 10))},
        {"date_of_birth": "1850-01-01"},
    ],
    ids=lambda change: "-".join(map(str, change.items()))[:40],
)
def test_invalid_registration_is_refused(api, session, outbox, change):
    response = api.post(URL, json=FORM | change)

    assert response.status_code == 422
    assert session.scalar(select(func.count()).select_from(User)) == 0
    assert outbox == []


@pytest.mark.parametrize("name", ["Zoé", "O'Brien", "N’Diaye", "St-Jean Jr.", "李", "अनिल"])
def test_real_names_are_accepted(api, session, name):
    assert api.post(URL, json=FORM | {"last_name": name}).status_code == 202
    assert session.scalars(select(Patient.last_name)).one() == name


def test_malformed_link_is_refused(api):
    for token in ("court", "\0" * 43, "a" * 10_000):
        response = api.post("/api/v1/auth/verify-email", json={"token": token})
        assert response.status_code == 422


def test_age_limit_is_exact(api):
    today = clinic_today()
    birthday = date(today.year - 14, today.month, min(today.day, 28))

    assert api.post(URL, json=FORM | {"date_of_birth": str(birthday)}).status_code == 202


def test_refusal_never_repeats_the_password(api):
    response = api.post(URL, json=FORM | {"password": "secret-nadia-1"})

    assert response.status_code == 422
    assert "secret-nadia-1" not in response.text


def test_existing_account_gets_the_same_answer(api, session, outbox):
    first = api.post(URL, json=FORM)
    session.execute(update(User).values(email_verified_at=datetime.now(UTC)))
    second = api.post(URL, json=FORM | {"password": "un-autre-mot-de-passe"})

    assert (first.status_code, first.json()) == (second.status_code, second.json())
    assert session.scalar(select(func.count()).select_from(User)) == 1
    assert outbox[1].subject == "Vous avez déjà un compte"


def test_email_follows_the_chosen_language(api, outbox):
    api.post(URL, json=FORM | {"language": "en"})

    assert outbox[0].subject == "Confirm your email address"


def test_link_verifies_the_address_once(api, session, outbox):
    api.post(URL, json=FORM)
    token = token_from(outbox[0])

    assert api.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 204
    assert session.scalars(select(User)).one().email_verified_at is not None
    again = api.post("/api/v1/auth/verify-email", json={"token": token})
    assert (again.status_code, again.json()["detail"]["code"]) == (400, "invalid_link")


def test_token_is_not_stored_in_clear(api, session, outbox):
    api.post(URL, json=FORM)

    assert session.scalars(select(EmailToken)).one().token_hash != token_from(outbox[0])


def test_expired_link_is_refused(api, session, outbox):
    api.post(URL, json=FORM)
    session.execute(update(EmailToken).values(expires_at=datetime.now(UTC)))

    response = api.post("/api/v1/auth/verify-email", json={"token": token_from(outbox[0])})
    assert response.status_code == 400


def test_new_link_replaces_the_old_one(api, outbox):
    api.post(URL, json=FORM)
    api.post("/api/v1/auth/resend-verification", json={"email": "NADIA@example.com"})
    old, new = map(token_from, outbox)

    assert api.post("/api/v1/auth/verify-email", json={"token": old}).status_code == 400
    assert api.post("/api/v1/auth/verify-email", json={"token": new}).status_code == 204


def test_resend_does_not_reveal_unknown_addresses(api, outbox):
    api.post(URL, json=FORM)
    known = api.post("/api/v1/auth/resend-verification", json={"email": FORM["email"]})
    unknown = api.post("/api/v1/auth/resend-verification", json={"email": "x@example.com"})

    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(outbox) == 2


def test_short_address_does_not_block_passwords():
    assert password_problem("canot-violet-sur-la-riviere", "a@example.com") is None


def test_new_registration_replaces_an_unconfirmed_one(api, session, outbox):
    """Le mot de passe d'un tiers ne survit pas à l'inscription du titulaire."""
    api.post(URL, json=FORM | {"accept_electronic_communications": True})
    third_party_hash = session.scalars(select(User)).one().password_hash
    api.post(URL, json=FORM | {"password": "mot-de-passe-du-titulaire", "last_name": "Vraie"})
    old, new = map(token_from, outbox)

    session.expire_all()
    assert session.scalars(select(User)).one().password_hash != third_party_hash
    assert session.scalars(select(Patient)).one().last_name == "Vraie"
    active = select(Consent.type).where(Consent.revoked_at.is_(None))
    assert session.scalars(active).all() == ["privacy_policy"]
    assert api.post("/api/v1/auth/verify-email", json={"token": old}).status_code == 400
    assert api.post("/api/v1/auth/verify-email", json={"token": new}).status_code == 204


def test_simultaneous_registrations_create_one_account():
    engine = create_engine(TEST_DATABASE_URL, pool_size=8)
    data = RegisterRequest(**FORM)

    def register(_):
        with Session(engine) as session:
            return register_patient(session, data)

    try:
        with ThreadPoolExecutor(8) as pool:
            emails = list(pool.map(register, range(8)))
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(User)) == 1
            unused = (
                select(func.count()).select_from(EmailToken).where(EmailToken.used_at.is_(None))
            )
            assert session.scalar(unused) == 1
        assert len(emails) == 8
    finally:
        with Session(engine) as session:
            # Base de test seulement : le déclencheur du journal refuserait ce nettoyage.
            session.execute(text("SET LOCAL session_replication_role = replica"))
            session.execute(text("TRUNCATE users CASCADE"))
            session.commit()
        engine.dispose()
