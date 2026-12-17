from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.routers.dependencies import CurrentUser, DbSession, require_role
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
        items=[
            PatientAppointment(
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
            for appointment, therapist, service in rows
        ],
        total=total,
        **page.model_dump(),
    )
