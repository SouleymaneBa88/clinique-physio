"""Configuration lue dans l'environnement (fichier api/.env en local, Render en ligne)."""

import base64
import binascii
import secrets
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def parse_key(value: str) -> bytes:
    """Décode une clé de chiffrement en base64 et vérifie qu'elle fait 32 octets (AES-256)."""
    try:
        key = base64.b64decode(value, validate=True)
    except binascii.Error:
        key = b""
    if len(key) != 32:
        raise ValueError("ENCRYPTION_KEY doit contenir 32 octets en base64")
    return key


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
    # Chiffre les champs sensibles. La perdre rend ces champs illisibles pour toujours.
    encryption_key: SecretStr | None = None
    # Pendant une rotation seulement : l'ancienne clé, encore lue, jamais utilisée pour écrire.
    encryption_key_previous: SecretStr | None = None

    # Adresse du site, utilisée dans les liens envoyés par courriel.
    public_web_url: str = "http://localhost:5175"
    email_from: str = "ne-pas-repondre@example.com"
    # En ligne, Brevo envoie par HTTPS ; en local, Mailpit reçoit par SMTP.
    brevo_api_key: SecretStr | None = None
    smtp_host: str | None = None
    smtp_port: int = 1025

    # Assistant (ADR 0010). Sans clé, l'assistant répond 503 ; le reste de l'API fonctionne.
    gemini_api_key: SecretStr | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_chat_model: str = "gemini-3.8-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    # Modèles de secours, essayés dans l'ordre quand le principal est saturé (503), à court
    # de quota (429) ou trop lent. Chacun a sa propre capacité chez Google.
    gemini_fallback_models: list[str] = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    # Fragments donnés au modèle, et similarité cosinus minimale pour répondre.
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_min_score: float = Field(default=0.55, ge=0, le=1)

    # Paiement du dépôt (ADR 0012). Sans clé, le paiement répond 503 ; le reste fonctionne.
    stripe_secret_key: SecretStr | None = None
    # Signature des webhooks, lue par la route du webhook (L2-04).
    stripe_webhook_secret: SecretStr | None = None
    stripe_api_url: str = "https://api.stripe.com"
    # Clé publique, remise au navigateur pour afficher le champ carte de Stripe (ADR 0012).
    stripe_publishable_key: str | None = None

    @field_validator("gemini_api_key", "stripe_secret_key", "stripe_webhook_secret")
    @classmethod
    def empty_is_none(cls, value: SecretStr | None) -> SecretStr | None:
        """Une variable vide (« STRIPE_SECRET_KEY= ») compte comme absente."""
        return value if value and value.get_secret_value() else None

    @field_validator("stripe_secret_key")
    @classmethod
    def test_mode_only(cls, value: SecretStr | None) -> SecretStr | None:
        """Refuse une clé Stripe de production : seul le mode test est permis."""
        # Projet de cours aux données fictives : une vraie carte ne doit jamais être débitée.
        if value and not value.get_secret_value().startswith(("sk_test_", "rk_test_")):
            raise ValueError("STRIPE_SECRET_KEY doit être une clé de test (sk_test_ ou rk_test_)")
        return value

    @field_validator("stripe_publishable_key")
    @classmethod
    def public_test_key_only(cls, value: str | None) -> str | None:
        """Refuse une clé publique Stripe de production (pk_live_)."""
        if not value:
            return None
        if not value.startswith("pk_test_"):
            raise ValueError("STRIPE_PUBLISHABLE_KEY doit être une clé de test (pk_test_)")
        return value

    @field_validator("encryption_key", "encryption_key_previous")
    @classmethod
    def check_key(cls, value: SecretStr | None) -> SecretStr | None:
        """Vérifie le format de la clé de chiffrement dès le démarrage."""
        if value is None or not value.get_secret_value():
            return None
        parse_key(value.get_secret_value())
        return value

    @field_validator("cors_origins")
    @classmethod
    def check_origins(cls, value: list[str]) -> list[str]:
        """Refuse « * » et retire la barre oblique finale de chaque origine CORS."""
        # « * » laisserait n'importe quel site appeler l'API avec le témoin de connexion.
        if "*" in value:
            raise ValueError("CORS_ORIGINS doit nommer chaque origine")
        return [origin.rstrip("/") for origin in value]

    @model_validator(mode="after")
    def require_production_key(self) -> "Settings":
        """En production, refuse de démarrer sans ENCRYPTION_KEY."""
        # Sans clé, l'API démarrerait puis échouerait à chaque donnée chiffrée (code QR du
        # personnel, contact d'urgence, notes cliniques). Mieux vaut refuser le démarrage :
        # l'hébergeur garde alors l'ancienne version en ligne.
        if self.environment == "production" and self.encryption_key is None:
            raise ValueError("ENCRYPTION_KEY est obligatoire en production")
        return self

    @property
    def trusted_origins(self) -> set[str]:
        """Origines acceptées pour l'en-tête Origin : CORS_ORIGINS plus l'adresse du site."""
        return {*self.cors_origins, self.public_web_url.rstrip("/")}

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str | None) -> str | None:
        """Ajoute le nom du pilote psycopg à une URL PostgreSQL qui n'en a pas."""
        # Neon fournit une URL « postgresql:// » ; SQLAlchemy a besoin du nom du pilote.
        if value and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def check_previous_key(self) -> "Settings":
        """Pendant une rotation, l'ancienne clé doit accompagner une nouvelle clé, différente."""
        previous = self.encryption_key_previous
        if previous is None:
            return self
        if self.encryption_key is None:
            raise ValueError("ENCRYPTION_KEY_PREVIOUS exige une nouvelle ENCRYPTION_KEY")
        if previous.get_secret_value() == self.encryption_key.get_secret_value():
            raise ValueError("ENCRYPTION_KEY_PREVIOUS doit différer de ENCRYPTION_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    """Configuration lue une seule fois, puis gardée en cache (lru_cache). Les tests vident le
    cache avec get_settings.cache_clear().
    """
    return Settings()
