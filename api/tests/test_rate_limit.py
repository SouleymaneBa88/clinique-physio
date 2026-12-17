from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.config import Settings
from app.core.passwords import hash_password
from app.models import AuditLog, User
from app.services import authentication
from app.services.authentication import InvalidCredentialsError, lock_duration
from tests.conftest import TEST_DATABASE_URL
from tests.factories import add_user

AUTH = "/api/v1/auth"
PASSWORD = "canot-violet-sur-la-riviere"


@pytest.fixture(scope="module")
def password_hash():
    return hash_password(PASSWORD)


@pytest.fixture
def patient(session, password_hash):
    return add_user(session, password_hash=password_hash, email_verified_at=datetime.now(UTC))


@pytest.fixture
def online(monkeypatch):
    """Comme en ligne, derrière Cloudflare et Vercel."""
    settings = Settings(environment="production")
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)


def login(api, password=PASSWORD, email="anne@example.com", **headers):
    body = {"email": email, "password": password, "client_app": "mobile"}
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return api.post(f"{AUTH}/login", json=body, headers=names)


def test_five_failures_lock_the_account(api, session, outbox, patient):
    failures = [login(api, "mauvais") for _ in range(5)]
    locked = login(api)

    # Même réponse que pour un mauvais mot de passe : le blocage ne révèle pas le compte.
    assert (locked.status_code, locked.text) == (401, failures[0].text)
    assert [email.subject for email in outbox] == ["Connexions bloquées pour quelques minutes"]
    actions = session.scalars(select(AuditLog.action)).all()
    assert (actions.count("auth.login_failed"), actions.count("auth.account_locked")) == (6, 1)


def test_lock_ends_by_itself(api, session, patient):
    for _ in range(5):
        login(api, "mauvais")
    patient.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()

    assert login(api).status_code == 200
    session.refresh(patient)
    assert (patient.failed_login_count, patient.locked_until) == (0, None)


def test_attempts_during_a_lock_do_not_extend_it(api, session, patient):
    for _ in range(5):
        login(api, "mauvais")
    session.refresh(patient)
    end = patient.locked_until
    login(api, "mauvais")
    session.refresh(patient)

    assert (patient.locked_until, patient.failed_login_count) == (end, 5)


def test_success_forgets_earlier_failures(api, patient):
    for _ in range(4):
        login(api, "mauvais")
    assert login(api).status_code == 200
    login(api, "mauvais")
    assert login(api).status_code == 200


def test_old_lock_is_forgotten(api, session, patient):
    patient.failed_login_count = 9
    patient.locked_until = datetime.now(UTC) - timedelta(hours=25)
    session.flush()
    login(api, "mauvais")

    assert login(api).status_code == 200


def test_lock_grows_but_stays_short():
    minutes = [lock_duration(failures).total_seconds() / 60 for failures in (5, 6, 7, 8, 9, 5000)]
    assert minutes == [1, 2, 4, 8, 15, 15]


def test_simultaneous_attempts_cannot_exceed_the_limit(monkeypatch):
    """Vingt essais partis ensemble : cinq mots de passe comparés, pas un de plus."""
    engine = create_engine(TEST_DATABASE_URL, pool_size=20)
    attempts = []
    original = authentication.start_attempt

    def spy(*args):
        result = original(*args)
        attempts.append(result)
        return result

    monkeypatch.setattr(authentication, "start_attempt", spy)

    def attempt(_):
        with Session(engine) as session, pytest.raises(InvalidCredentialsError):
            authentication.log_in(session, "anne@example.com", "mauvais", "mobile")

    try:
        with Session(engine) as session:
            add_user(session, password_hash=hash_password(PASSWORD))
            session.commit()
        with ThreadPoolExecutor(20) as pool:
            list(pool.map(attempt, range(20)))
        assert sum(attempt.allowed for attempt in attempts) == 5
        assert sum(attempt.first_lock for attempt in attempts) == 1
        with Session(engine) as session:
            assert session.scalars(select(User.failed_login_count)).one() == 5
    finally:
        with Session(engine) as session:
            # Base de test seulement : le déclencheur du journal refuserait ce nettoyage.
            session.execute(text("SET LOCAL session_replication_role = replica"))
            session.execute(text("TRUNCATE users CASCADE"))
            session.commit()
        engine.dispose()


def test_one_visitor_is_slowed_down(api):
    statuses = [login(api, email=f"inconnu{n}@example.com").status_code for n in range(11)]
    refused = login(api)

    assert statuses == [401] * 10 + [429]
    assert refused.json()["detail"]["code"] == "too_many_requests"
    assert 1 <= int(refused.headers["retry-after"]) <= 60


def test_site_visitors_do_not_block_each_other(api, online):
    relay = "203.0.113.10"
    for _ in range(11):
        blocked = login(api, cf_connecting_ip=relay, x_forwarded_for="198.51.100.1, 203.0.113.10")
    other = login(api, cf_connecting_ip=relay, x_forwarded_for="198.51.100.2, 203.0.113.10")

    assert (blocked.status_code, other.status_code) == (429, 401)


def test_forged_address_does_not_bypass_the_limit(api, online, monkeypatch):
    monkeypatch.setattr(authentication, "verify_password", lambda *_: False)
    statuses = [
        login(api, cf_connecting_ip="203.0.113.66", x_forwarded_for=f"198.51.100.{n}").status_code
        for n in range(61)
    ]

    assert statuses == [401] * 60 + [429]


def test_audit_keeps_the_visitor_address(api, session, online):
    login(api, cf_connecting_ip="203.0.113.10", x_forwarded_for="198.51.100.7")
    login(api, cf_connecting_ip="203.0.113.10", x_forwarded_for="<script>")

    addresses = [str(ip) for ip in session.scalars(select(AuditLog.ip).order_by(AuditLog.id))]
    assert addresses == ["198.51.100.7", "203.0.113.10"]


def test_headers_are_ignored_outside_production(api):
    statuses = [login(api, x_forwarded_for=f"198.51.100.{n}").status_code for n in range(11)]
    assert statuses[-1] == 429


def test_ipv6_block_counts_as_one_visitor():
    assert rate_limit.network("2001:db8:1:2::a") == rate_limit.network("2001:db8:1:2:ffff::b")
    assert rate_limit.network("2001:db8:1:2::a") != rate_limit.network("2001:db8:1:3::a")


def test_one_mailbox_cannot_be_flooded(api, outbox):
    """La limite vaut aussi pour une adresse inconnue, donc elle ne révèle rien."""
    for email in ("inconnu@example.com", "INCONNU@example.com", "Inconnu@example.com"):
        response = api.post(f"{AUTH}/resend-verification", json={"email": email})
        assert response.status_code == 202

    refused = api.post(f"{AUTH}/resend-verification", json={"email": "inconnu@example.com"})
    assert refused.status_code == 429
