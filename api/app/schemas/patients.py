"""Profil du patient et contact en cas d'urgence."""

import uuid
from datetime import date

from pydantic import BaseModel

from app.schemas.auth import EmergencyContact
from app.schemas.availability import ClinicDatetime


class PatientRecord(BaseModel):
    """Réponse de GET /therapist/patients/{id} : identité et coordonnées du patient, contact
    d'urgence déchiffré.
    """

    id: uuid.UUID
    first_name: str
    last_name: str
    date_of_birth: date
    phone: str
    emergency_contact: EmergencyContact | None


class CarePatient(BaseModel):
    """Ligne de la liste des patients d'un thérapeute : ni téléphone ni contact d'urgence."""

    id: uuid.UUID
    first_name: str
    last_name: str
    date_of_birth: date
    last_visit: ClinicDatetime | None
    next_visit: ClinicDatetime | None
