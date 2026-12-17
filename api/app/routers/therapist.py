import uuid

from fastapi import APIRouter, Depends, status

from app.models import AvailabilityException
from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.availability import (
    Absence,
    AbsenceRequest,
    AvailabilityResponse,
    CreatedAbsence,
    WeeklyPeriod,
    WeeklySchedule,
)
from app.schemas.patients import PatientRecord
from app.services import availability, care, patients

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


@router.get("/availability", summary="Lire son horaire et ses absences à venir")
def read_availability(session: DbSession, actor: CurrentActor) -> AvailabilityResponse:
    rules, absences = availability.read_availability(session, actor.user_id)
    return AvailabilityResponse(
        periods=[WeeklyPeriod.model_validate(rule) for rule in rules],
        absences=[Absence(**absence_fields(absence)) for absence in absences],
    )


@router.put(
    "/availability",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remplacer son horaire hebdomadaire",
)
def replace_schedule(data: WeeklySchedule, session: DbSession, actor: CurrentActor) -> None:
    """Les rendez-vous déjà pris ne changent pas."""
    availability.replace_schedule(session, actor, data.periods)


@router.post(
    "/availability/absences", status_code=status.HTTP_201_CREATED, summary="Ajouter une absence"
)
def add_absence(data: AbsenceRequest, session: DbSession, actor: CurrentActor) -> CreatedAbsence:
    """N'annule aucun rendez-vous : la réponse dit combien sont à déplacer."""
    absence, to_move = availability.add_absence(session, actor, data)
    return CreatedAbsence(**absence_fields(absence), appointments_to_move=to_move)


@router.delete(
    "/availability/absences/{absence_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une de ses absences",
)
def remove_absence(absence_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> None:
    availability.remove_absence(session, actor, absence_id)


def absence_fields(absence: AvailabilityException) -> dict:
    return {
        "id": absence.id,
        "start": absence.during.lower,
        "end": absence.during.upper,
        "reason": absence.reason,
    }
