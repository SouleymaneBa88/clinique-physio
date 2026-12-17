import uuid
from datetime import date

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.availability import ClinicDatetime
from app.schemas.fields import StrictModel


class DeskAppointment(BaseModel):
    """Ligne de l'horaire de l'accueil : aucune information clinique."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    patient_id: uuid.UUID
    patient_name: str
    patient_phone: str
    therapist_id: uuid.UUID
    therapist_name: str
    service_name_fr: str
    service_name_en: str
    room: str | None


class DeskSchedule(BaseModel):
    date: date
    appointments: list[DeskAppointment]


class PatientAppointment(BaseModel):
    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    therapist_name: str
    service_name_fr: str
    service_name_en: str
    price_cents: int
    deposit_cents: int


class HoldRequest(StrictModel):
    service_id: uuid.UUID
    therapist_id: uuid.UUID | None = Field(
        default=None, description="Vide : premier thérapeute disponible à cette heure"
    )
    start: AwareDatetime = Field(description="Début d'une plage donnée par /availability")


class HeldAppointment(BaseModel):
    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    hold_expires_at: ClinicDatetime
    therapist_id: uuid.UUID
    service_id: uuid.UUID
    price_cents: int
    deposit_cents: int


class TherapistAppointment(BaseModel):
    """Ligne de son propre horaire."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    patient_id: uuid.UUID
    patient_name: str
    service_name_fr: str
    service_name_en: str
    room: str | None


class TherapistSchedule(BaseModel):
    date: date
    appointments: list[TherapistAppointment]


class PatientVisit(BaseModel):
    """Rendez-vous de l'historique d'un patient, avec n'importe quel thérapeute."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    therapist_id: uuid.UUID
    therapist_name: str
    service_name_fr: str
    service_name_en: str
