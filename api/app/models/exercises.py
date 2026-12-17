"""Programmes d'exercices à domicile (B-EXE-01 à 03)."""

import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    LargeBinary,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UuidPk


class Exercise(Base):
    """Exercice de la bibliothèque, en français et en anglais."""

    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint("default_sets BETWEEN 1 AND 10", name="default_sets"),
        CheckConstraint("default_reps BETWEEN 1 AND 100", name="default_reps"),
    )

    id: Mapped[UuidPk]
    name_fr: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    description_fr: Mapped[str] = mapped_column(Text)
    description_en: Mapped[str] = mapped_column(Text)
    instructions_fr: Mapped[str] = mapped_column(Text)
    instructions_en: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    default_sets: Mapped[int]
    default_reps: Mapped[int]
    # Un exercice retiré reste dans les programmes déjà attribués.
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class Program(Base):
    """Programme attribué par un thérapeute à un patient (B-EXE-02)."""

    __tablename__ = "programs"
    __table_args__ = (CheckConstraint("weeks BETWEEN 1 AND 52", name="weeks"),)

    id: Mapped[UuidPk]
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patients.id"), index=True)
    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), index=True)
    start_date: Mapped[date]
    weeks: Mapped[int]
    # Consignes personnelles : renseignement de santé, chiffré comme les notes.
    notes_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[CreatedAt]


class ProgramItem(Base):
    """Exercice d'un programme, avec sa dose."""

    __tablename__ = "program_items"
    __table_args__ = (
        CheckConstraint("sets BETWEEN 1 AND 10", name="sets"),
        CheckConstraint("reps BETWEEN 1 AND 100", name="reps"),
        CheckConstraint("frequency BETWEEN 1 AND 14", name="frequency"),
        CheckConstraint("position >= 0", name="position"),
        UniqueConstraint("program_id", "position"),
    )

    id: Mapped[UuidPk]
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id"))
    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.id"), index=True)
    sets: Mapped[int]
    reps: Mapped[int]
    # Séances par semaine.
    frequency: Mapped[int]
    position: Mapped[int]


class ExerciseLog(Base):
    """Séance faite par le patient (B-EXE-03).

    L'identifiant vient du téléphone : un même envoi répété ne crée pas de doublon.
    """

    __tablename__ = "exercise_logs"
    __table_args__ = (CheckConstraint("pain_level BETWEEN 0 AND 10", name="pain_level"),)

    id: Mapped[UuidPk]
    program_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("program_items.id"), index=True)
    done_at: Mapped[Timestamp]
    pain_level: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[CreatedAt]
