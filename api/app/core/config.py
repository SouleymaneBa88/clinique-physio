from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration lue dans les variables d'environnement ou dans api/.env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["local", "test", "production"] = "local"
    # Compte aux droits limités, utilisé par l'API.
    database_url: str
    # Compte propriétaire, utilisé seulement par Alembic. Par défaut : le même que l'API.
    migration_database_url: str | None = None
    cors_origins: list[str] = []
    log_level: str = "INFO"

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str | None) -> str | None:
        # Neon fournit une URL « postgresql:// » ; SQLAlchemy a besoin du nom du pilote.
        if value and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
