import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.passwords import hash_password
from app.models import AuditLog, EmailToken, User
from app.services import authentication
from tests.factories import add_user

AUTH = "/api/v1/auth"
OLD = "canot-violet-sur-la-riviere"
NEW = "montagne-orange-en-hiver"


@pytest.fixture(scope="module")
def password_hash():
    return hash_password(OLD)


@pytest.fixture
def patient(session, password_hash):
    return add_user(session, password_hash=password_hash, email_verified_at=datetime.now(UTC))


def ask(api, email="anne@example.com"):
    return api.post(f"{AUTH}/forgot-password", json={"email": email})


def reset(api, token, password=NEW):
    return api.post(f"{AUTH}/reset-password", json={"token": token, "password": password})


def login(api, password, email="anne@example.com"):
    body = {"email": email, "password": password, "client_app": "mobile"}
    return api.post(f"{AUTH}/login", json=body)


def token_from(email) -> str:
    return re.search(r"#jeton=(\S+)", email.body).group(1)


def test_password_can_be_replaced(api, session, outbox, patient):
    ask(api, "ANNE@example.com")
    assert reset(api, token_from(outbox[0])).status_code == 204

    assert login(api, OLD).status_code == 401
    assert login(api, NEW).status_code == 200
    assert [email.subject for email in outbox] == [
        "Choisissez un nouveau mot de passe",
        "Votre mot de passe a été modifié",
    ]
    actions = session.scalars(select(AuditLog.action).order_by(AuditLog.id)).all()
    assert actions[:2] == ["auth.password_reset_requested", "auth.password_reset"]


def test_answer_never_reveals_an_account(api, session, outbox, patient):
    add_user(session, "inactif@example.com", is_active=False)
    answers = [ask(api, e) for e in ("anne@example.com", "inconnu@example.com")]
    answers.append(ask(api, "inactif@example.com"))

    assert {r.status_code for r in answers} == {202}
    assert len({r.text for r in answers}) == 1
    assert [email.to for email in outbox] == ["anne@example.com"]


def test_every_session_is_closed(api, outbox, patient):
    tokens = login(api, OLD).json()
    ask(api)
    reset(api, token_from(outbox[0]))

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert api.get(f"{AUTH}/me", headers=headers).status_code == 401
    body = {"refresh_token": tokens["refresh_token"]}
    assert api.post(f"{AUTH}/refresh", json=body).status_code == 401


def test_login_started_before_the_reset_is_refused(api, session, patient, monkeypatch):
    def reset_meanwhile(*_):
        session.execute(update(User).values(password_hash="nouvelle-empreinte"))
        return True

    monkeypatch.setattr(authentication, "verify_password", reset_meanwhile)
    assert login(api, OLD).status_code == 401


def test_link_works_once(api, outbox, patient):
    ask(api)
    token = token_from(outbox[0])

    assert reset(api, token).status_code == 204
    again = reset(api, token, "encore-un-autre-mot-de-passe")
    assert (again.status_code, again.json()["detail"]["code"]) == (400, "invalid_link")


def test_only_the_last_link_works(api, outbox, patient):
    ask(api)
    ask(api)
    old, new = map(token_from, outbox)

    assert reset(api, old).status_code == 400
    assert reset(api, new).status_code == 204


def test_link_expires_after_30_minutes(api, session, outbox, patient):
    ask(api)
    expires_at = session.scalars(select(EmailToken.expires_at)).one()
    assert timedelta(minutes=29) < expires_at - datetime.now(UTC) <= timedelta(minutes=30)
    session.execute(update(EmailToken).values(expires_at=datetime.now(UTC)))

    assert reset(api, token_from(outbox[0])).status_code == 400


@pytest.mark.parametrize("password", ["trop-court", "Password1234", "anne-en-vacances"])
def test_weak_password_is_refused_and_the_link_kept(api, outbox, patient, password):
    ask(api)
    token = token_from(outbox[0])
    refused = reset(api, token, password)

    assert (refused.status_code, refused.json()["detail"]["code"]) == (422, "weak_password")
    assert password not in refused.text
    assert reset(api, token).status_code == 204


def test_each_link_has_one_purpose(api, session, outbox, password_hash):
    add_user(session, password_hash=password_hash)
    api.post(f"{AUTH}/resend-verification", json={"email": "anne@example.com"})
    ask(api)
    verification, forgotten = map(token_from, outbox)

    assert reset(api, verification).status_code == 400
    response = api.post(f"{AUTH}/verify-email", json={"token": forgotten})
    assert response.status_code == 400


def test_reset_unlocks_and_confirms_the_account(api, session, outbox, password_hash):
    user = add_user(session, password_hash=password_hash)
    user.failed_login_count = 7
    user.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    session.flush()
    ask(api)
    reset(api, token_from(outbox[0]))

    assert login(api, NEW).status_code == 200


def test_staff_still_needs_the_second_factor(api, session, outbox, password_hash):
    add_user(session, "paul@example.com", "therapist", password_hash=password_hash)
    ask(api, "paul@example.com")
    reset(api, token_from(outbox[0]))

    assert login(api, NEW, "paul@example.com").json()["mfa_required"] is True


def test_deactivated_account_cannot_use_its_link(api, session, outbox, patient):
    ask(api)
    patient.is_active = False
    session.flush()

    assert reset(api, token_from(outbox[0])).status_code == 400


def test_mailbox_cannot_be_flooded(api, outbox, patient):
    statuses = [ask(api).status_code for _ in range(4)]

    assert statuses == [202, 202, 202, 429]
    assert len(outbox) == 3
