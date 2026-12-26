"""Programmes d'exercices, leurs exercices et les séances faites par le patient."""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.clinic_time import clinic_today
from app.schemas.fields import IsoDate, StrictModel

MAX_ITEMS = 20
# Un programme commence au plus tard dans 60 jours, comme une réservation.
MAX_START_DAYS = 60


def check_multiline_text(value: str) -> str:
    """Accepte le texte imprimable, les retours à la ligne et les tabulations."""
    if not all(c.isprintable() or c in "\n\t" for c in value):
        raise ValueError("Ce texte contient des caractères non autorisés")
    return value


ProgramNotes = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(check_multiline_text),
]


class Exercise(BaseModel):
    """Exercice de la bibliothèque, en deux langues."""

    id: uuid.UUID
    name_fr: str
    name_en: str
    description_fr: str
    description_en: str
    instructions_fr: str
    instructions_en: str
    image_url: str | None
    default_sets: int
    default_reps: int


class ProgramItemRequest(StrictModel):
    """Exercice d'un programme et sa dose : séries, répétitions, séances par semaine."""

    exercise_id: uuid.UUID
    sets: int | None = Field(default=None, ge=1, le=10, description="Vide : dose de l'exercice")
    reps: int | None = Field(default=None, ge=1, le=100, description="Vide : dose de l'exercice")
    frequency: int = Field(ge=1, le=14, description="Séances par semaine")


class ProgramRequest(StrictModel):
    """Corps de POST /therapist/patients/{id}/programs."""

    start_date: IsoDate
    weeks: int = Field(ge=1, le=52)
    notes: ProgramNotes | None = None
    items: list[ProgramItemRequest] = Field(min_length=1, max_length=MAX_ITEMS)

    @model_validator(mode="after")
    def check_program(self) -> Self:
        """Exige un début entre aujourd'hui et MAX_START_DAYS jours, et chaque exercice une seule
        fois.
        """
        today = clinic_today()
        if not today <= self.start_date <= today + timedelta(days=MAX_START_DAYS):
            raise ValueError(f"Le programme commence entre aujourd'hui et {MAX_START_DAYS} jours")
        exercises = [item.exercise_id for item in self.items]
        if len(set(exercises)) != len(exercises):
            raise ValueError("Chaque exercice ne figure qu'une fois dans le programme")
        return self


class ProgramItem(BaseModel):
    """Exercice d'un programme tel qu'il est lu."""

    id: uuid.UUID
    exercise_id: uuid.UUID
    name_fr: str
    name_en: str
    sets: int
    reps: int
    frequency: int
    position: int


class AdherenceWeek(BaseModel):
    """Une semaine du programme : séances prévues et faites (B-EXE-04)."""

    week: int = Field(description="Numéro de la semaine, à partir de 1")
    start: date = Field(description="Premier jour de la semaine du programme")
    planned: int = Field(description="Séances prévues : la somme des fréquences des exercices")
    done: int = Field(description="Séances cochées par le patient, à l'heure de la clinique")
    pain_average: float | None = Field(
        description="Douleur moyenne notée cette semaine, de 0 à 10 ; null sans note"
    )


class Program(BaseModel):
    """Programme vu par le thérapeute, avec l'adhésion semaine par semaine."""

    id: uuid.UUID
    patient_id: uuid.UUID
    therapist_id: uuid.UUID
    therapist_name: str
    start_date: date
    end_date: date = Field(description="Dernier jour inclus")
    weeks: int
    notes: str | None
    created_at: datetime
    items: list[ProgramItem]
    adherence: list[AdherenceWeek] = Field(
        description="Chaque semaine du programme, de la première à la dernière"
    )


class PatientProgramItem(BaseModel):
    """Exercice du programme, tel que le patient le voit."""

    id: uuid.UUID
    exercise_id: uuid.UUID
    name_fr: str
    name_en: str
    description_fr: str
    description_en: str
    instructions_fr: str
    instructions_en: str
    image_url: str | None
    sets: int
    reps: int
    frequency: int = Field(description="Séances par semaine")
    position: int
    done_this_week: int = Field(description="Séances cochées depuis le début de la semaine")
    last_done_at: datetime | None


class PatientProgram(BaseModel):
    """Programme en cours vu par le patient, avec la semaine actuelle."""

    id: uuid.UUID
    therapist_name: str
    start_date: date
    end_date: date = Field(description="Dernier jour inclus")
    weeks: int
    week: int = Field(description="Semaine en cours, à partir de 1 ; 0 avant le début")
    notes: str | None
    items: list[PatientProgramItem]


class SessionLogRequest(StrictModel):
    """Corps de POST /me/program/logs : séance faite et douleur de 0 à 10. L'identifiant vient de
    l'application, pour qu'un second envoi ne crée pas de doublon.
    """

    id: uuid.UUID = Field(description="Créé par l'application : un second envoi ne crée rien")
    program_item_id: uuid.UUID
    done_at: AwareDatetime | None = Field(default=None, description="Vide : maintenant")
    pain_level: int | None = Field(default=None, ge=0, le=10)


class SessionLog(BaseModel):
    """Séance enregistrée."""

    id: uuid.UUID
    program_item_id: uuid.UUID
    done_at: datetime
    pain_level: int | None
