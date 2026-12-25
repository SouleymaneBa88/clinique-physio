"""Disponibilités hebdomadaires et absences des thérapeutes."""

import re
import uuid
from datetime import datetime, time
from itertools import pairwise
from typing import Annotated, Any, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.clinic_time import CLINIC_TIMEZONE
from app.schemas.fields import StrictModel

GRID_MINUTES = 15
MAX_ABSENCE_DAYS = 366


def check_time_format(value: Any) -> Any:
    """Exige une heure au format HH:MM."""
    if isinstance(value, time):
        return value
    if not isinstance(value, str) or not re.fullmatch(r"\d{2}:\d{2}", value, re.ASCII):
        raise ValueError("L'heure doit être au format HH:MM")
    return value


def check_grid(value: time) -> time:
    """Exige une heure sur la grille de 15 minutes."""
    if value.minute % GRID_MINUTES:
        raise ValueError(f"L'heure doit tomber sur un multiple de {GRID_MINUTES} minutes")
    return value


def check_plain_text(value: str) -> str:
    """Refuse les caractères non imprimables."""
    if not value.isprintable():
        raise ValueError("Ce texte contient des caractères non autorisés")
    return value


def check_datetime_format(value: Any) -> Any:
    """Exige une date et heure ISO 8601 ; refuse un nombre de secondes."""
    # Pydantic accepterait aussi un nombre de secondes.
    if not isinstance(value, str | datetime) or (isinstance(value, str) and value.isdigit()):
        raise ValueError("Date et heure attendues au format ISO 8601, avec le fuseau")
    return value


LocalTime = Annotated[
    time,
    BeforeValidator(check_time_format),
    AfterValidator(check_grid),
    PlainSerializer(lambda value: value.strftime("%H:%M"), return_type=str),
]
Instant = Annotated[AwareDatetime, BeforeValidator(check_datetime_format)]
# Renvoyé avec le décalage de Montréal, par exemple 2027-03-01T09:00:00-05:00.
ClinicDatetime = Annotated[
    datetime, AfterValidator(lambda value: value.astimezone(CLINIC_TIMEZONE))
]
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(check_plain_text),
]


class WeeklyPeriod(StrictModel):
    """Période de travail hebdomadaire, en heure de Montréal."""

    model_config = ConfigDict(from_attributes=True)

    weekday: Annotated[int, Field(ge=1, le=7, description="1 = lundi, 7 = dimanche", strict=True)]
    start_time: LocalTime
    end_time: LocalTime

    @model_validator(mode="after")
    def check_order(self) -> Self:
        """Refuse une période qui finit avant de commencer."""
        if self.end_time <= self.start_time:
            raise ValueError("La fin doit suivre le début")
        return self


class WeeklySchedule(StrictModel):
    """Corps de PUT /therapist/availability : tout l'horaire hebdomadaire, qui remplace l'ancien."""

    periods: Annotated[list[WeeklyPeriod], Field(max_length=28)]

    @field_validator("periods")
    @classmethod
    def check_overlaps(cls, value: list[WeeklyPeriod]) -> list[WeeklyPeriod]:
        """Refuse deux périodes du même jour qui se chevauchent, puis les trie."""
        ordered = sorted(value, key=lambda p: (p.weekday, p.start_time))
        for before, after in pairwise(ordered):
            if before.weekday == after.weekday and after.start_time < before.end_time:
                raise ValueError("Deux périodes du même jour se chevauchent")
        return ordered


class AbsenceRequest(StrictModel):
    """Corps de POST /therapist/availability/absences."""

    start: Instant
    end: Instant
    reason: ShortText | None = None

    @model_validator(mode="after")
    def check_period(self) -> Self:
        """Refuse une absence inversée, de plus d'un an ou déjà terminée."""
        if self.end <= self.start:
            raise ValueError("La fin doit suivre le début")
        if (self.end - self.start).days > MAX_ABSENCE_DAYS:
            raise ValueError("Une absence dure au plus un an")
        if self.end <= datetime.now(CLINIC_TIMEZONE):
            raise ValueError("Cette absence est déjà terminée")
        return self


class Absence(BaseModel):
    """Absence enregistrée."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    reason: str | None


class CreatedAbsence(Absence):
    """Absence créée, avec le nombre de rendez-vous déjà pris pendant cette absence, que la
    clinique doit déplacer.
    """

    # Rendez-vous déjà pris pendant l'absence : la clinique doit les déplacer.
    appointments_to_move: int


class AvailabilityResponse(BaseModel):
    """Réponse de GET /therapist/availability : horaire hebdomadaire et absences à venir."""

    periods: list[WeeklyPeriod]
    absences: list[Absence]


class Slot(BaseModel):
    """Plage libre. Rien n'indique pourquoi les autres heures sont prises (R7)."""

    start: ClinicDatetime
    end: ClinicDatetime
    therapist_id: uuid.UUID


class SlotsResponse(BaseModel):
    """Réponse de GET /availability : plages libres d'un service, en UTC."""

    service_id: uuid.UUID
    timezone: str
    slots: list[Slot]
