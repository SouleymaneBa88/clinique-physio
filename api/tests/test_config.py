import base64

import pytest
from pydantic import ValidationError

from app.core.config import Settings

URL = "postgresql+psycopg://x:x@127.0.0.1/x"
KEY = base64.b64encode(bytes(32)).decode()


def settings(**values) -> Settings:
    # Sans api/.env : seules les valeurs données ici comptent.
    return Settings(_env_file=None, database_url=URL, **values)


def test_production_refuses_to_start_without_encryption_key(monkeypatch):
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    with pytest.raises(ValidationError, match="ENCRYPTION_KEY est obligatoire en production"):
        settings(environment="production")


def test_production_refuses_an_empty_encryption_key(monkeypatch):
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    with pytest.raises(ValidationError, match="obligatoire"):
        settings(environment="production", encryption_key="")


def test_production_refuses_an_invalid_encryption_key():
    with pytest.raises(ValidationError, match="32 octets"):
        settings(environment="production", encryption_key="trop-courte")


def test_production_starts_with_a_valid_key():
    assert settings(environment="production", encryption_key=KEY).encryption_key is not None


def test_local_starts_without_encryption_key(monkeypatch):
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    assert settings(environment="local").encryption_key is None
