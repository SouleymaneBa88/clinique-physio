import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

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
from app.schemas.fields import IsoDate
from app.schemas.pages import Page, Paging
from app.schemas.patients import CarePatient, PatientRecord
from app.schemas.schedule import PatientVisit, TherapistAppointment, TherapistSchedule
from app.services import availability, care, patients, schedule

# Le rôle est exigé pour tout le groupe : une nouvelle route ne peut pas l'oublier.
router = APIRouter(
    prefix="/therapist", tags=["Thérapeute"], dependencies=[Depends(require_role("therapist"))]
)


@router.get("/schedule", summary="Lire son horaire")
def read_schedule(
    session: DbSession,
    actor: CurrentActor,
    day: Annotated[IsoDate, Query(alias="date", description="Jour à la clinique")],
) -> TherapistSchedule:
    """Seulement ses propres rendez-vous. Chaque consultation est journalisée."""
    therapist = care.get_therapist(session, actor.user_id)
    return TherapistSchedule(
        date=day,
        appointments=[
            TherapistAppointment(
                id=appointment.id,
                start=appointment.during.lower,
                end=appointment.during.upper,
                status=appointment.status,
                patient_id=patient.id,
                patient_name=f"{patient.first_name} {patient.last_name}",
                service_name_fr=service.name_fr,
                service_name_en=service.name_en,
                room=room.name if room else None,
            )
            for appointment, patient, service, room in schedule.therapist_schedule(
                session, actor, therapist.id, day
            )
        ],
    )


@router.get("/patients", summary="Lister ses patients")
def list_patients(session: DbSession, actor: CurrentActor, page: Paging) -> Page[CarePatient]:
    """Seulement les patients liés par une relation de soins, triés par nom."""
    rows, total = care.list_patients(session, actor, page.limit, page.offset)
    return Page[CarePatient](
        items=[
            CarePatient(
                id=patient.id,
                first_name=patient.first_name,
                last_name=patient.last_name,
                date_of_birth=patient.date_of_birth,
                last_visit=last_visit,
                next_visit=next_visit,
            )
            for patient, last_visit, next_visit in rows
        ],
        total=total,
        **page.model_dump(),
    )


@router.get(
    "/patients/{patient_id}/appointments", summary="Lire l'historique des rendez-vous d'un patient"
)
def read_patient_history(
    patient_id: uuid.UUID, session: DbSession, actor: CurrentActor, page: Paging
) -> Page[PatientVisit]:
    """Avec tous les thérapeutes, le plus récent d'abord. Répond 404 sans relation de soins."""
    rows, total = care.patient_history(session, actor, patient_id, page.limit, page.offset)
    return Page[PatientVisit](
        items=[
            PatientVisit(
                id=appointment.id,
                start=appointment.during.lower,
                end=appointment.during.upper,
                status=appointment.status,
                therapist_id=therapist.id,
                therapist_name=f"{therapist.first_name} {therapist.last_name}",
                service_name_fr=service.name_fr,
                service_name_en=service.name_en,
            )
            for appointment, therapist, service in rows
        ],
        total=total,
        **page.model_dump(),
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
