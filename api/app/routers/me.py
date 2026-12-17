import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.routers.dependencies import CurrentActor, CurrentUser, DbSession, require_role
from app.schemas.pages import Page, Paging
from app.schemas.schedule import PatientAppointment
from app.services import schedule

router = APIRouter(prefix="/me", tags=["Patient"], dependencies=[Depends(require_role("patient"))])


@router.get("/appointments", summary="Lister ses rendez-vous")
def list_appointments(
    session: DbSession,
    user: CurrentUser,
    page: Paging,
    period: Annotated[
        Literal["upcoming", "past"], Query(description="À venir ou passés")
    ] = "upcoming",
) -> Page[PatientAppointment]:
    rows, total = schedule.patient_appointments(
        session, user.id, period == "past", page.limit, page.offset
    )
    return Page[PatientAppointment](
        items=[appointment_body(*row) for row in rows],
        total=total,
        **page.model_dump(),
    )


@router.get("/appointments/{appointment_id}", summary="Lire un de ses rendez-vous")
def read_appointment(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> PatientAppointment:
    """Seulement les siens : 404 pour celui d'un autre patient, comme pour un inconnu."""
    return appointment_body(*schedule.patient_appointment(session, actor, appointment_id))


def appointment_body(appointment, therapist, service) -> PatientAppointment:
    return PatientAppointment(
        id=appointment.id,
        start=appointment.during.lower,
        end=appointment.during.upper,
        status=appointment.status,
        therapist_name=f"{therapist.first_name} {therapist.last_name}",
        service_name_fr=service.name_fr,
        service_name_en=service.name_en,
        price_cents=appointment.price_cents,
        deposit_cents=appointment.deposit_cents,
    )
