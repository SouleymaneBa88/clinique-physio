from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.fields import IsoDate
from app.schemas.schedule import DeskAppointment, DeskSchedule
from app.services import schedule

router = APIRouter(
    prefix="/desk", tags=["Accueil"], dependencies=[Depends(require_role("receptionist"))]
)


@router.get("/schedule", summary="Lire l'horaire d'une journée")
def read_schedule(
    session: DbSession,
    actor: CurrentActor,
    day: Annotated[IsoDate, Query(alias="date", description="Jour à la clinique")],
) -> DeskSchedule:
    """Aucune information clinique. Chaque consultation est journalisée."""
    return DeskSchedule(
        date=day,
        appointments=[
            DeskAppointment(
                id=appointment.id,
                start=appointment.during.lower,
                end=appointment.during.upper,
                status=appointment.status,
                patient_id=patient.id,
                patient_name=f"{patient.first_name} {patient.last_name}",
                patient_phone=patient.phone,
                therapist_id=therapist.id,
                therapist_name=f"{therapist.first_name} {therapist.last_name}",
                service_name_fr=service.name_fr,
                service_name_en=service.name_en,
                room=room.name if room else None,
            )
            for appointment, patient, therapist, service, room in schedule.desk_schedule(
                session, actor, day
            )
        ],
    )
