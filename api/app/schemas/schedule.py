import uuid
from datetime import date

from pydantic import BaseModel

from app.schemas.availability import ClinicDatetime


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
