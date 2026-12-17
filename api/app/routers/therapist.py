import uuid

from fastapi import APIRouter, Depends

from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.patients import PatientRecord
from app.services import care, patients

# Le rôle est exigé pour tout le groupe : une nouvelle route ne peut pas l'oublier.
router = APIRouter(
    prefix="/therapist", tags=["Thérapeute"], dependencies=[Depends(require_role("therapist"))]
)


@router.get("/patients/{patient_id}", summary="Ouvrir le dossier d'un de ses patients")
def read_patient(patient_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> PatientRecord:
    """Répond 404 sans relation de soins. Chaque accès est journalisé."""
    patient = care.open_record(session, actor, patient_id)
    return PatientRecord(
        id=patient.id,
        first_name=patient.first_name,
        last_name=patient.last_name,
        date_of_birth=patient.date_of_birth,
        phone=patient.phone,
        emergency_contact=patients.read_emergency_contact(patient),
    )
