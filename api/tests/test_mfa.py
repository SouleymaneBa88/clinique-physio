import base64
import json
from datetime import UTC, datetime, timedelta

import pyotp
import pytest
from cryptography.exceptions import InvalidTag
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.core import encryption
from app.core.config import Settings
from app.core.database import get_session
from app.core.encryption import decrypt, encrypt
from app.core.errors import register_error_handlers
from app.core.passwords import hash_password
from app.main import app
from app.models import AuditLog, AuthSession, Patient
from app.routers.dependencies import CurrentUser
from app.services import mfa
from scripts.reset_mfa import reset_mfa
from tests.factories import add_user

AUTH = "/api/v1/auth"
PASSWORD = "canot-violet-sur-la-riviere"
START = 1_800_000_000


@pytest.fixture(scope="module")
def password_hash():
    return hash_password(PASSWORD)


@pytest.fixture
def therapist(session, password_hash):
    return add_user(
        session,
        "paul@example.com",
        "therapist",
        password_hash=password_hash,
        email_verified_at=datetime.now(UTC),
    )


@pytest.fixture
def patient(session, password_hash):
    return add_user(session, password_hash=password_hash, email_verified_at=datetime.now(UTC))


@pytest.fixture
def clock(monkeypatch):
    """Horloge des codes, avancée à la main."""

    class Clock:
        now = START

        def code(self, secret, offset=0):
            return pyotp.TOTP(secret).at(self.now + offset)

    fake = Clock()
    monkeypatch.setattr(mfa.time, "time", lambda: fake.now)
    return fake


@pytest.fixture
def staff_api(session):
    """Une route du personnel, protégée comme le seront toutes les suivantes."""
    staff_app = FastAPI()
    register_error_handlers(staff_app)
    staff_app.dependency_overrides[get_session] = lambda: session

    @staff_app.get("/agenda")
    def agenda(user: CurrentUser) -> str:
        return user.email

    return TestClient(staff_app)


def login(api, email="paul@example.com"):
    body = {"email": email, "password": PASSWORD, "client_app": "mobile"}
    return api.post(f"{AUTH}/login", json=body)


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def setup(api, tokens):
    return api.post(f"{AUTH}/mfa/setup", headers=bearer(tokens))


def verify(api, tokens, code, action="verify"):
    return api.post(f"{AUTH}/mfa/{action}", json={"code": code}, headers=bearer(tokens))


def enable(api, clock, email="paul@example.com"):
    """Active la MFA, puis avance l'horloge pour qu'un nouveau code soit disponible."""
    tokens = login(api, email).json()
    secret = setup(api, tokens).json()["secret"]
    assert verify(api, tokens, clock.code(secret)).status_code == 204
    clock.now += 60
    return secret, tokens


def test_every_route_is_protected_unless_listed():
    """Oublier la protection d'une nouvelle route fait échouer ce test."""
    public = {
        "/api/v1/health",
        "/api/v1/availability",
        "/api/v1/services",
        "/api/v1/therapists",
        # Assistant ouvert aux visiteurs : aucun accès aux comptes ni aux dossiers.
        "/api/v1/chat/messages",
        "/api/v1/chat/feedback",
        # Appelée par Stripe : protégée par la signature du webhook, pas par une connexion.
        "/api/v1/payments/webhook",
        *(
            f"{AUTH}/{name}"
            for name in (
                "register",
                "verify-email",
                "resend-verification",
                "login",
                "refresh",
                "logout",
                "forgot-password",
                "reset-password",
            )
        ),
    }
    unprotected = {
        path
        for path, operations in app.openapi()["paths"].items()
        for operation in operations.values()
        if "security" not in operation
    }
    assert unprotected == public


def test_staff_token_without_mfa_is_refused(api, staff_api, clock, therapist):
    tokens = login(api).json()
    assert (tokens["mfa_required"], tokens["mfa_configured"]) == (True, False)
    refused = staff_api.get("/agenda", headers=bearer(tokens))
    assert (refused.status_code, refused.json()["detail"]["code"]) == (403, "mfa_required")

    secret = setup(api, tokens).json()["secret"]
    assert staff_api.get("/agenda", headers=bearer(tokens)).status_code == 403
    verify(api, tokens, clock.code(secret))
    assert staff_api.get("/agenda", headers=bearer(tokens)).status_code == 200


def test_code_is_asked_again_at_each_login(api, staff_api, session, clock, therapist):
    secret, _ = enable(api, clock)
    tokens = login(api).json()

    assert (tokens["mfa_required"], tokens["mfa_configured"]) == (True, True)
    assert staff_api.get("/agenda", headers=bearer(tokens)).status_code == 403
    assert verify(api, tokens, clock.code(secret)).status_code == 204
    renewed = api.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]}).json()
    assert renewed["mfa_required"] is False
    actions = session.scalars(select(AuditLog.action)).all()
    assert (actions.count("auth.mfa_enabled"), actions.count("auth.mfa_verified")) == (1, 2)


def test_code_works_once(api, clock, therapist):
    """A3 : un code vu par-dessus l'épaule ne sert plus."""
    secret, _ = enable(api, clock)
    code = clock.code(secret)

    assert verify(api, login(api).json(), code).status_code == 204
    again = verify(api, login(api).json(), code)
    assert (again.status_code, again.json()["detail"]["code"]) == (400, "invalid_code")


@pytest.mark.parametrize(("offset", "expected"), [(-60, 400), (-30, 204), (30, 204), (60, 400)])
def test_small_clock_difference_is_tolerated(api, clock, therapist, offset, expected):
    tokens = login(api).json()
    secret = setup(api, tokens).json()["secret"]

    assert verify(api, tokens, clock.code(secret, offset)).status_code == expected


def test_secret_is_encrypted_and_bound_to_its_account(api, session, clock, therapist, patient):
    secret, _ = enable(api, clock)
    session.refresh(therapist)
    stored = therapist.mfa_secret_encrypted

    assert secret.encode() not in stored
    assert decrypt(stored, mfa.secret_context(therapist)) == secret
    with pytest.raises(InvalidTag):
        decrypt(stored, mfa.secret_context(patient))
    with pytest.raises(InvalidTag):
        decrypt(b"\x02" + stored[1:], mfa.secret_context(therapist))


def test_enabled_mfa_cannot_be_replaced(api, clock, therapist):
    """Connaître le mot de passe ne permet pas d'installer un autre téléphone."""
    enable(api, clock)

    assert setup(api, login(api).json()).json()["detail"]["code"] == "mfa_already_enabled"


def test_setup_needs_a_recent_login(api, session, therapist):
    tokens = login(api).json()
    past = datetime.now(UTC) - timedelta(minutes=11)
    session.execute(update(AuthSession).values(created_at=past))

    assert setup(api, tokens).json()["detail"]["code"] == "recent_login_required"


def test_wrong_codes_lock_the_account(api, session, clock, therapist, outbox):
    secret, _ = enable(api, clock)
    tokens = login(api).json()
    for _ in range(5):
        assert verify(api, tokens, "000000").status_code == 400

    assert verify(api, tokens, clock.code(secret)).status_code == 400
    assert login(api).status_code == 401
    assert outbox[-1].subject == "Connexions bloquées pour quelques minutes"


def test_new_login_does_not_give_new_attempts(api, session, clock, therapist):
    secret, _ = enable(api, clock)
    for _ in range(4):
        assert verify(api, login(api).json(), "000000").status_code == 400
    session.refresh(therapist)
    assert therapist.failed_login_count == 4

    tokens = login(api).json()
    assert verify(api, tokens, clock.code(secret)).status_code == 204
    session.refresh(therapist)
    assert (therapist.failed_login_count, therapist.locked_until) == (0, None)


def test_login_after_a_lock_keeps_the_failures(api, session, clock, therapist):
    enable(api, clock)
    therapist.failed_login_count = 6
    therapist.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()
    tokens = login(api).json()
    session.refresh(therapist)
    assert therapist.failed_login_count == 6

    verify(api, tokens, "000000")
    session.refresh(therapist)
    assert therapist.locked_until - datetime.now(UTC) > timedelta(minutes=3)


def test_patient_can_enable_and_disable(api, staff_api, clock, patient, outbox):
    tokens = login(api, "anne@example.com").json()
    assert tokens["mfa_required"] is False
    secret, verified = enable(api, clock, "anne@example.com")

    # Une session ouverte avant l'activation doit elle aussi fournir un code.
    assert staff_api.get("/agenda", headers=bearer(tokens)).status_code == 403
    assert verify(api, tokens, clock.code(secret), "disable").status_code == 403
    assert verify(api, verified, clock.code(secret), "disable").status_code == 204
    assert login(api, "anne@example.com").json()["mfa_required"] is False
    assert [email.subject for email in outbox] == [
        "Vérification en deux étapes activée",
        "Vérification en deux étapes désactivée",
    ]


def test_staff_cannot_disable(api, clock, therapist):
    secret, tokens = enable(api, clock)

    response = verify(api, tokens, clock.code(secret), "disable")
    assert (response.status_code, response.json()["detail"]["code"]) == (403, "mfa_mandatory")


def test_mfa_routes_need_a_connection_and_a_setup(api, therapist):
    assert api.post(f"{AUTH}/mfa/setup").status_code == 401
    assert api.post(f"{AUTH}/mfa/verify", json={"code": "123456"}).status_code == 401
    tokens = login(api).json()
    assert verify(api, tokens, "123456").json()["detail"]["code"] == "mfa_not_configured"
    for code in ("12345", "1234567", "١٢٣٤٥٦", "abcdef", 123456):
        assert verify(api, tokens, code).status_code == 422


def test_lost_phone_can_be_replaced(api, session, clock, therapist):
    _, tokens = enable(api, clock)

    assert reset_mfa(session, "PAUL@example.com") is True
    assert api.get(f"{AUTH}/me", headers=bearer(tokens)).status_code == 401
    assert setup(api, login(api).json()).status_code == 200
    assert reset_mfa(session, "inconnu@example.com") is False


def test_emergency_contact_is_encrypted(api, session):
    form = {
        "email": "nadia@example.com",
        "password": PASSWORD,
        "first_name": "Nadia",
        "last_name": "Fictive",
        "date_of_birth": "1988-04-12",
        "phone": "514 555-0142",
        "accept_privacy_policy": True,
        "emergency_contact": {"name": "Omar Fictif", "phone": "514 555-0199"},
    }
    assert api.post(f"{AUTH}/register", json=form).status_code == 202

    patient = session.scalars(select(Patient)).one()
    assert b"Omar" not in patient.emergency_contact_encrypted
    text = decrypt(patient.emergency_contact_encrypted, f"patients.emergency_contact:{patient.id}")
    assert json.loads(text) == {"name": "Omar Fictif", "phone": "5145550199"}


def test_missing_key_only_stops_encryption(api, therapist, monkeypatch):
    monkeypatch.setattr(encryption, "get_settings", lambda: Settings(encryption_key=""))

    response = setup(api, login(api).json())
    assert (response.status_code, response.json()["detail"]["code"]) == (
        503,
        "encryption_unavailable",
    )


@pytest.mark.parametrize("key", ["pas-du-base64!", base64.b64encode(b"court").decode()])
def test_bad_key_stops_the_api(key):
    with pytest.raises(ValueError):
        Settings(encryption_key=key)


def test_same_text_never_gives_the_same_result():
    assert encrypt("texte", "a:1") != encrypt("texte", "a:1")
