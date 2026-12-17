import secrets
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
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
    # Clé de signature des jetons d'accès. Sans réglage, une clé aléatoire est créée à
    # chaque démarrage : les applications renouvellent alors simplement leur jeton.
    jwt_secret: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(48)), min_length=32
    )

    # Adresse du site, utilisée dans les liens envoyés par courriel.
    public_web_url: str = "http://localhost:5175"
    email_from: str = "ne-pas-repondre@example.com"
    # En ligne, Brevo envoie par HTTPS ; en local, Mailpit reçoit par SMTP.
    brevo_api_key: SecretStr | None = None
    smtp_host: str | None = None
    smtp_port: int = 1025

    @field_validator("cors_origins")
    @classmethod
    def check_origins(cls, value: list[str]) -> list[str]:
        # « * » laisserait n'importe quel site appeler l'API avec le témoin de connexion.
        if "*" in value:
            raise ValueError("CORS_ORIGINS doit nommer chaque origine")
        return [origin.rstrip("/") for origin in value]

    @property
    def trusted_origins(self) -> set[str]:
        return {*self.cors_origins, self.public_web_url.rstrip("/")}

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
