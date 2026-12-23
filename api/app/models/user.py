"""Comptes : courriel, mot de passe, rôle, langue, blocage et vérification en deux étapes."""

from sqlalchemy import BigInteger, CheckConstraint, Index, LargeBinary, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UuidPk


class User(Base):
    """Compte commun à tous les rôles."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('patient', 'therapist', 'receptionist', 'admin')", name="role"),
        CheckConstraint("language IN ('fr', 'en')", name="language"),
        CheckConstraint("failed_login_count >= 0", name="failed_login_count"),
        CheckConstraint(
            "mfa_enabled_at IS NULL OR mfa_secret_encrypted IS NOT NULL", name="mfa_secret"
        ),
        # « Anne@exemple.ca » et « anne@exemple.ca » désignent le même compte.
        Index("uq_users_email_lower", func.lower(text("email")), unique=True),
    )

    id: Mapped[UuidPk]
    email: Mapped[str] = mapped_column(Text)
    # Vide tant qu'un patient inscrit par l'accueil n'a pas activé son compte.
    password_hash: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text, server_default="fr")
    email_verified_at: Mapped[Timestamp | None]
    mfa_secret_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    mfa_enabled_at: Mapped[Timestamp | None]
    mfa_last_step: Mapped[int | None] = mapped_column(BigInteger)
    failed_login_count: Mapped[int] = mapped_column(server_default="0")
    locked_until: Mapped[Timestamp | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    last_login_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]
