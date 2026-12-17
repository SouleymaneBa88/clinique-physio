import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from app.core.clinic_time import clinic_today
from app.schemas.fields import IsoDate, StrictModel

MAX_ITEMS = 20
# Un programme commence au plus tard dans 60 jours, comme une réservation.
MAX_START_DAYS = 60


def check_multiline_text(value: str) -> str:
    if not all(c.isprintable() or c in "\n\t" for c in value):
        raise ValueError("Ce texte contient des caractères non autorisés")
    return value


ProgramNotes = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(check_multiline_text),
]


class Exercise(BaseModel):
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
    exercise_id: uuid.UUID
    sets: int | None = Field(default=None, ge=1, le=10, description="Vide : dose de l'exercice")
    reps: int | None = Field(default=None, ge=1, le=100, description="Vide : dose de l'exercice")
    frequency: int = Field(ge=1, le=14, description="Séances par semaine")


class ProgramRequest(StrictModel):
    start_date: IsoDate
    weeks: int = Field(ge=1, le=52)
    notes: ProgramNotes | None = None
    items: list[ProgramItemRequest] = Field(min_length=1, max_length=MAX_ITEMS)

    @model_validator(mode="after")
    def check_program(self) -> Self:
        today = clinic_today()
        if not today <= self.start_date <= today + timedelta(days=MAX_START_DAYS):
            raise ValueError(f"Le programme commence entre aujourd'hui et {MAX_START_DAYS} jours")
        exercises = [item.exercise_id for item in self.items]
        if len(set(exercises)) != len(exercises):
            raise ValueError("Chaque exercice ne figure qu'une fois dans le programme")
        return self


class ProgramItem(BaseModel):
    id: uuid.UUID
    exercise_id: uuid.UUID
    name_fr: str
    name_en: str
    sets: int
    reps: int
    frequency: int
    position: int


class Program(BaseModel):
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
