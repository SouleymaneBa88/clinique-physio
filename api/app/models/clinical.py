"""Notes cliniques SOAP, chiffrées, rattachées à un rendez-vous et signées par le thérapeute."""

import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    LargeBinary,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UuidPk


class ClinicalNote(Base):
    """Note de séance SOAP, chiffrée (B-CLN-02). Jamais supprimée (RA-B-07).

    Une fois signée, la note ne change plus ; une correction crée un addenda, version
    suivante sur le même rendez-vous (B-CLN-03). Un déclencheur le garantit (migration 0007).
    """

    __tablename__ = "clinical_notes"
    __table_args__ = (
        CheckConstraint("version >= 1", name="version"),
        # Seule la version 1 est l'originale ; chaque autre version corrige une note.
        CheckConstraint("(version = 1) = (amends_note_id IS NULL)", name="amends_note_id"),
        UniqueConstraint("appointment_id", "version"),
        # Cible de la clé ci-dessous : un addenda corrige une note du même rendez-vous.
        UniqueConstraint("id", "appointment_id"),
        ForeignKeyConstraint(
            ["amends_note_id", "appointment_id"],
            ["clinical_notes.id", "clinical_notes.appointment_id"],
            name="fk_clinical_notes_amends_same_appointment",
        ),
    )

    id: Mapped[UuidPk]
    appointment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("appointments.id"))
    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), index=True)
    # Les quatre parties SOAP, chiffrées ensemble avec la clé hors de la base.
    content_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    version: Mapped[int] = mapped_column(server_default=text("1"))
    amends_note_id: Mapped[uuid.UUID | None]
    signed_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]
