import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import create_engine, select, text, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError
from app.core.passwords import hash_password, verify_password
from app.core.tokens import new_access_token
from app.models import AuditLog, AuthSession, RefreshToken
from app.routers.dependencies import Connection, MfaRequiredError, get_current_user
from app.services import authentication
from tests.conftest import TEST_DATABASE_URL
from tests.factories import add_patient, add_user

AUTH = "/api/v1/auth"
PASSWORD = "canot-violet-sur-la-rivière"
SITE = {"Origin": "http://localhost:5175"}


@pytest.fixture(scope="module")
def password_hash():
    return hash_password(PASSWORD)


@pytest.fixture
def patient(session, password_hash):
    return add_user(session, password_hash=password_hash, email_verified_at=datetime.now(UTC))


@pytest.fixture
def therapist(session, password_hash):
    return add_user(
        session,
        "paul@example.com",
        "therapist",
        password_hash=password_hash,
        email_verified_at=datetime.now(UTC),
    )


def login(api, email="anne@example.com", password=PASSWORD, client_app="mobile", headers=None):
    body = {"email": email, "password": password, "client_app": client_app}
    return api.post(f"{AUTH}/login", json=body, headers=headers or {})


def refresh(api, token):
    return api.post(f"{AUTH}/refresh", json={"refresh_token": token})


def me(api, access_token):
    return api.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {access_token}"})


def test_login_gives_access_to_the_account(api, session, patient):
    tokens = login(api, email="ANNE@example.com").json()

    assert (tokens["expires_in"], tokens["mfa_required"]) == (600, False)
    assert me(api, tokens["access_token"]).json()["email"] == "anne@example.com"
    assert session.scalars(select(AuditLog.action)).all() == ["auth.login"]
    assert session.scalars(select(RefreshToken)).one().token_hash != tokens["refresh_token"]


def test_the_account_gives_the_first_name_for_the_greeting(api, session, patient):
    tokens = login(api).json()
    assert me(api, tokens["access_token"]).json()["first_name"] is None

    add_patient(session, patient)
    assert me(api, tokens["access_token"]).json()["first_name"] == "Anne"


def test_every_failed_login_looks_the_same(api, session, patient, password_hash):
    add_user(session, "inactif@example.com", password_hash=password_hash, is_active=False)
    add_user(session, "telephone@example.com")
    attempts = [
        login(api, password="mauvais-mot-de-passe"),
        login(api, email="inconnu@example.com"),
        login(api, email="inactif@example.com"),
        login(api, email="telephone@example.com"),
    ]

    assert {r.status_code for r in attempts} == {401}
    assert len({r.text for r in attempts}) == 1
    assert session.scalars(select(AuditLog.action)).all() == ["auth.login_failed"] * 4


def test_unverified_address_is_told_only_with_the_password(api, session, password_hash):
    add_user(session, "neuf@example.com", password_hash=password_hash)

    assert login(api, email="neuf@example.com").json()["detail"]["code"] == "email_not_verified"
    wrong = login(api, email="neuf@example.com", password="mauvais-mot-de-passe")
    assert wrong.json()["detail"]["code"] == "invalid_credentials"


def test_accents_match_whatever_the_keyboard(password_hash):
    assert verify_password("canot-violet-sur-la-rivière", password_hash)


@pytest.mark.parametrize(
    "change", [{"password": ""}, {"password": "x" * 257}, {"client_app": "tv"}, {"role": "admin"}]
)
def test_invalid_login_is_refused(api, change):
    body = {"email": "anne@example.com", "password": PASSWORD, "client_app": "mobile"}
    assert api.post(f"{AUTH}/login", json=body | change).status_code == 422


def test_web_token_stays_in_a_protected_cookie(api, patient):
    response = login(api, client_app="web", headers=SITE)

    assert "refresh_token" not in response.json()
    cookie = response.headers["set-cookie"].lower()
    for option in ("httponly", "secure", "samesite=strict", "path=/api/v1/auth"):
        assert option in cookie

    renewed = api.post(f"{AUTH}/refresh", headers=SITE)
    assert renewed.status_code == 200
    assert "refresh_token" not in renewed.json()


def test_web_token_is_refused_outside_its_cookie(api, patient):
    login(api, client_app="web", headers=SITE)
    token = api.cookies["refresh_token"]
    api.cookies.clear()

    assert refresh(api, token).status_code == 401


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://pirate.example"}])
def test_other_sites_cannot_use_the_cookie(api, patient, headers):
    assert login(api, client_app="web", headers=headers).status_code == 403
    login(api, client_app="web", headers=SITE)

    for path in ("refresh", "logout"):
        response = api.post(f"{AUTH}/{path}", headers=headers)
        assert (response.status_code, response.json()["detail"]["code"]) == (
            403,
            "untrusted_origin",
        )


def test_reused_token_closes_the_session(api, session, patient):
    first = login(api).json()
    second = refresh(api, first["refresh_token"]).json()
    assert second["refresh_token"] != first["refresh_token"]

    assert refresh(api, first["refresh_token"]).status_code == 401
    assert refresh(api, second["refresh_token"]).status_code == 401
    assert me(api, second["access_token"]).status_code == 401
    assert "auth.token_reused" in session.scalars(select(AuditLog.action)).all()


def test_logout_stops_every_token_at_once(api, session, patient):
    tokens = login(api).json()
    other = login(api).json()
    body = {"refresh_token": tokens["refresh_token"]}

    assert api.post(f"{AUTH}/logout", json=body).status_code == 204
    assert me(api, tokens["access_token"]).status_code == 401
    assert refresh(api, tokens["refresh_token"]).status_code == 401
    assert me(api, other["access_token"]).status_code == 200
    assert api.post(f"{AUTH}/logout", json=body).status_code == 204


def test_web_logout_removes_the_cookie(api, patient):
    login(api, client_app="web", headers=SITE)
    api.post(f"{AUTH}/logout", headers=SITE)

    assert "refresh_token" not in api.cookies
    assert api.post(f"{AUTH}/refresh").status_code == 401


def test_deactivated_account_loses_access_at_once(api, session, patient):
    tokens = login(api).json()
    patient.is_active = False
    session.flush()

    assert me(api, tokens["access_token"]).status_code == 401
    assert refresh(api, tokens["refresh_token"]).status_code == 401


def test_staff_is_logged_out_after_15_idle_minutes(api, session, therapist, patient):
    staff = login(api, email="paul@example.com").json()
    visitor = login(api).json()

    def idle_for(minutes):
        past = datetime.now(UTC) - timedelta(minutes=minutes)
        session.execute(update(AuthSession).values(last_used_at=past))

    idle_for(14)
    assert me(api, staff["access_token"]).status_code == 200
    # La requête précédente a compté comme une activité.
    last_used = session.scalars(
        select(AuthSession.last_used_at).where(AuthSession.user_id == therapist.id)
    ).one()
    assert datetime.now(UTC) - last_used < timedelta(minutes=1)

    idle_for(15)
    assert me(api, staff["access_token"]).status_code == 401
    assert refresh(api, staff["refresh_token"]).status_code == 401
    assert me(api, visitor["access_token"]).status_code == 200


def test_session_ends_even_when_active(api, session, patient):
    tokens = login(api).json()
    session.execute(update(AuthSession).values(expires_at=datetime.now(UTC)))

    assert refresh(api, tokens["refresh_token"]).status_code == 401


def test_staff_without_second_factor_is_limited(api, session, therapist):
    tokens = login(api, email="paul@example.com").json()
    assert tokens["mfa_required"] is True

    auth_session = session.scalars(select(AuthSession)).one()
    with pytest.raises(MfaRequiredError):
        get_current_user(Connection(therapist, auth_session))
    auth_session.mfa_verified = True
    assert get_current_user(Connection(therapist, auth_session)) is therapist


def forge(claims, key=None, algorithm="HS256"):
    secret = get_settings().jwt_secret.get_secret_value()
    return jwt.encode(claims, secret if key is None else key, algorithm=algorithm)


def test_forged_access_tokens_are_refused(api, session, patient):
    valid = login(api).json()["access_token"]
    claims = jwt.decode(valid, options={"verify_signature": False})
    past = datetime.now(UTC) - timedelta(seconds=1)
    forged = [
        "",
        "abc",
        forge(claims, key="une-autre-cle-de-trente-deux-caracteres"),
        forge(claims, key="", algorithm="none"),
        forge(claims | {"exp": past}),
        forge(claims | {"sub": "pas-un-uuid"}),
        forge(claims | {"iss": "autre"}),
        forge({k: v for k, v in claims.items() if k != "exp"}),
        # Vraie session, mais compte d'une autre personne.
        new_access_token(uuid.uuid4(), uuid.UUID(claims["sid"])),
    ]

    assert me(api, valid).status_code == 200
    assert [me(api, token).status_code for token in forged] == [401] * len(forged)
    assert api.get(f"{AUTH}/me").headers["www-authenticate"] == "Bearer"


def test_one_token_cannot_be_used_twice_at_the_same_time(password_hash):
    engine = create_engine(TEST_DATABASE_URL, pool_size=8)
    try:
        with Session(engine) as session:
            user = add_user(
                session, password_hash=password_hash, email_verified_at=datetime.now(UTC)
            )
            token = authentication.log_in(session, user.email, PASSWORD, "mobile").refresh

        def use(_):
            with Session(engine) as session:
                try:
                    return authentication.refresh(session, token, from_cookie=False)
                except UnauthorizedError:
                    return None

        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(use, range(8)))
        assert sum(result is not None for result in results) == 1
    finally:
        with Session(engine) as session:
            # Base de test seulement : le déclencheur du journal refuserait ce nettoyage.
            session.execute(text("SET LOCAL session_replication_role = replica"))
            session.execute(text("TRUNCATE users CASCADE"))
            session.commit()
        engine.dispose()


def test_large_body_is_refused(api):
    response = api.post(f"{AUTH}/login", content=b"x" * 70_000)
    assert (response.status_code, response.json()["detail"]["code"]) == (413, "body_too_large")

    chunks = (b"x" * 10_000 for _ in range(10))
    assert api.post(f"{AUTH}/login", content=chunks).status_code == 413


@pytest.mark.parametrize(
    "values", [{"cors_origins": ["*"]}, {"jwt_secret": "court"}, {"jwt_secret": ""}]
)
def test_unsafe_settings_stop_the_api(values):
    with pytest.raises(ValueError):
        Settings(**values)
