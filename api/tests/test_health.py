import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_session
from app.main import app


@pytest.mark.parametrize("path", ["/health", "/api/v1/health"])
def test_health_ok(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_database_is_down(client):
    broken = create_engine(
        "postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 1}
    )

    def broken_session():
        with Session(broken) as session:
            yield session

    app.dependency_overrides[get_session] = broken_session
    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"


def test_neon_url_gets_the_driver_name():
    settings = Settings(database_url="postgresql://u:p@host/db")

    assert settings.database_url == "postgresql+psycopg://u:p@host/db"
