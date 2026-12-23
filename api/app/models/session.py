"""Sessions de connexion, une par appareil, avec leur jeton de rafraîchissement haché."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UserFk, UuidPk


class AuthSession(Base):
    """Connexion d'un utilisateur depuis une application."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("client_app IN ('web', 'mobile', 'desktop')", name="client_app"),
    )

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk] = mapped_column(index=True)
    client_app: Mapped[str] = mapped_column(Text)
    mfa_verified: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[CreatedAt]
    last_used_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    expires_at: Mapped[Timestamp]
    revoked_at: Mapped[Timestamp | None]


class RefreshToken(Base):
    """Jeton à usage unique ; seule son empreinte est conservée."""

    __tablename__ = "refresh_tokens"

    id: Mapped[UuidPk]
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth_sessions.id"), index=True)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[CreatedAt]
    used_at: Mapped[Timestamp | None]


class EmailToken(Base):
    """Lien envoyé par courriel ; seule l'empreinte du jeton est conservée."""

    __tablename__ = "email_tokens"
    __table_args__ = (
        CheckConstraint("purpose IN ('verify_email', 'reset_password')", name="purpose"),
    )

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk] = mapped_column(index=True)
    purpose: Mapped[str] = mapped_column(Text)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[Timestamp]
    used_at: Mapped[Timestamp | None]
