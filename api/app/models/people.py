"""Patients, thérapeutes et patients confiés à un thérapeute (relation de soins)."""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, UserFk, UuidPk


class Patient(Base):
    """Profil du patient lié à un compte : identité, téléphone et contact d'urgence chiffré
    (AES-256-GCM).
    """

    __tablename__ = "patients"

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk] = mapped_column(unique=True)
    first_name: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str] = mapped_column(Text)
    date_of_birth: Mapped[date]
    phone: Mapped[str] = mapped_column(Text)
    emergency_contact_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[CreatedAt]


class Therapist(Base):
    """Profil public du thérapeute : profession, numéro de permis (imprimé sur les reçus),
    spécialités, langues et biographie.
    """

    __tablename__ = "therapists"
    __table_args__ = (
        CheckConstraint(
            "profession IN ('physiotherapist', 'rehabilitation_therapist')", name="profession"
        ),
    )

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk] = mapped_column(unique=True)
    first_name: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str] = mapped_column(Text)
    profession: Mapped[str] = mapped_column(Text)
    licence_number: Mapped[str] = mapped_column(Text, unique=True)
    specialties: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    languages: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    bio_fr: Mapped[str | None] = mapped_column(Text)
    bio_en: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(Text)


class CareAssignment(Base):
    """Patient confié explicitement à un thérapeute, sans rendez-vous."""

    __tablename__ = "care_assignments"

    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), primary_key=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id"), primary_key=True, index=True
    )
    assigned_by: Mapped[UserFk]
    created_at: Mapped[CreatedAt]
