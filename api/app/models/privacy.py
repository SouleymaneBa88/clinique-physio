import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, Text, func
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UserFk, UuidPk


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint("type IN ('privacy_policy', 'electronic_communications')", name="type"),
    )

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk] = mapped_column(index=True)
    type: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    granted_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    revoked_at: Mapped[Timestamp | None]


class AuditLog(Base):
    """Journal en ajout seulement : un déclencheur refuse toute modification."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("client_app IN ('web', 'mobile', 'desktop')", name="client_app"),
        Index(None, "patient_id", "created_at"),
        Index(None, "actor_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(Text)
    resource_type: Mapped[str | None] = mapped_column(Text)
    resource_id: Mapped[str | None] = mapped_column(Text)
    patient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("patients.id"))
    ip: Mapped[str | None] = mapped_column(INET)
    client_app: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
