import base64
import os
from datetime import UTC, datetime, timedelta

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://clinique:clinique@127.0.0.1:5435/clinique_test"
)

# Défini avant l'import de l'application, qui lit la configuration au chargement.
# Ces valeurs l'emportent sur api/.env : les tests n'utilisent jamais la base en ligne.
os.environ["ENVIRONMENT"] = "test"
os.environ["CORS_ORIGINS"] = '["http://localhost:5175"]'
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["MIGRATION_DATABASE_URL"] = TEST_DATABASE_URL
# Aucun test ne doit envoyer de vrai courriel.
os.environ["ENCRYPTION_KEY"] = base64.b64encode(bytes(32)).decode()
os.environ["SMTP_HOST"] = ""
os.environ["BREVO_API_KEY"] = ""
# Aucun test n'appelle le vrai Stripe : la clé de api/.env est ignorée.
os.environ["STRIPE_SECRET_KEY"] = ""
os.environ["STRIPE_WEBHOOK_SECRET"] = ""

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, make_url, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import get_engine, get_session  # noqa: E402
from app.core.rate_limit import storage  # noqa: E402
from app.core.tokens import new_access_token  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuthSession  # noqa: E402
from app.services.email import Email, get_email_sender  # noqa: E402
from tests.factories import add  # noqa: E402


def create_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    if url.host not in ("127.0.0.1", "localhost"):
        pytest.exit("Les tests refusent une base de données distante.", returncode=1)

    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config():
    return Config("alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def migrated_database(alembic_config):
    create_test_database()
    command.upgrade(alembic_config, "head")


@pytest.fixture
def session():
    """Session annulée à la fin de chaque test : aucune donnée ne reste."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as test_session:
            yield test_session
        transaction.rollback()


@pytest.fixture
def client():
    storage.reset()
    # HTTPS, sinon le témoin « Secure » ne serait jamais renvoyé.
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def outbox(client) -> list[Email]:
    """Courriels envoyés pendant le test."""
    sent: list[Email] = []
    app.dependency_overrides[get_email_sender] = lambda: sent.append
    return sent


@pytest.fixture
def api(client, session, outbox) -> TestClient:
    """Client HTTP relié à la session annulée en fin de test."""
    app.dependency_overrides[get_session] = lambda: session
    return client


@pytest.fixture
def connect(session):
    """En-tête d'une connexion complète, second facteur compris."""

    def headers(user, mfa_verified=True):
        auth_session = add(
            session,
            AuthSession(
                user_id=user.id,
                client_app="desktop",
                mfa_verified=mfa_verified,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            ),
        )
        return {"Authorization": f"Bearer {new_access_token(user.id, auth_session.id)}"}

    return headers
