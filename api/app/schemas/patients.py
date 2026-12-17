import uuid
from datetime import date

from pydantic import BaseModel

from app.schemas.auth import EmergencyContact


class PatientRecord(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    date_of_birth: date
    phone: str
    emergency_contact: EmergencyContact | None
