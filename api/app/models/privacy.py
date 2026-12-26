"""Consentements, journal d'audit, demandes liées à la vie privée et registre des
incidents (Loi 25)."""

import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, INET
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UserFk, UuidPk


class Consent(Base):
    """Consentement donné à l'inscription, avec la version de la politique acceptée et sa date
    (Loi 25).
    """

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


PRIVACY_REQUEST_TYPES = ("access", "deletion", "rectification")
PRIVACY_REQUEST_STATUSES = ("received", "in_progress", "completed", "refused")
OPEN_PRIVACY_STATUSES = ("received", "in_progress")


class PrivacyRequest(Base):
    """Demande d'un patient sur ses renseignements (B-ADM-04, Loi 25 : réponse en 30 jours)."""

    __tablename__ = "privacy_requests"
    __table_args__ = (
        CheckConstraint("type IN ('access', 'deletion', 'rectification')", name="type"),
        CheckConstraint(
            "status IN ('received', 'in_progress', 'completed', 'refused')", name="status"
        ),
        # Une demande terminée ou refusée a toujours une date, un auteur et une réponse.
        CheckConstraint(
            "(status IN ('completed', 'refused')) = (completed_at IS NOT NULL)", name="completed_at"
        ),
        # Une seule demande ouverte de chaque type par patient.
        Index(
            "uq_privacy_requests_open",
            "patient_id",
            "type",
            unique=True,
            postgresql_where=text("status IN ('received', 'in_progress')"),
        ),
    )

    id: Mapped[UuidPk]
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patients.id"), index=True)
    type: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="received")
    # Ce que le patient demande, surtout pour une rectification.
    details: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[CreatedAt]
    completed_at: Mapped[Timestamp | None]
    handled_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # Réponse au patient ; pour une suppression, ce qui est conservé et pourquoi.
    response: Mapped[str | None] = mapped_column(Text)


INCIDENT_RISKS = ("low", "medium", "high")
INCIDENT_DATA = ("identity", "contact", "health", "payment", "account")


class Incident(Base):
    """Registre des incidents de confidentialité (B-ADM-05, Loi 25). Jamais supprimé."""

    __tablename__ = "incident_register"
    __table_args__ = (
        CheckConstraint("risk_level IN ('low', 'medium', 'high')", name="risk_level"),
        CheckConstraint("discovered_at >= occurred_at", name="discovered_at"),
        CheckConstraint("people_affected IS NULL OR people_affected >= 0", name="people_affected"),
    )

    id: Mapped[UuidPk]
    occurred_at: Mapped[Timestamp]
    discovered_at: Mapped[Timestamp]
    description: Mapped[str] = mapped_column(Text)
    data_categories: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    people_affected: Mapped[int | None]
    risk_level: Mapped[str] = mapped_column(Text)
    measures: Mapped[str] = mapped_column(Text)
    # Avis à la Commission d'accès à l'information et aux personnes, si le risque est sérieux.
    cai_notified_at: Mapped[Timestamp | None]
    people_notified_at: Mapped[Timestamp | None]
    recorded_by: Mapped[UserFk]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[Timestamp | None]
