"""Routes publiques, à débit limité : services, thérapeutes et plages libres.

Fonctionnalités : B-AVL-01 et B-AVL-03. Côté web : web/src/api/catalogue.js (useServices,
useTherapists, useSlots), utilisé par HomePage, ServicesPage, TherapistsPage, BookingPage et
ReschedulePage. Logique : app/services/catalogue.py et app/services/availability.py (calcul dans
slots.py).
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.clinic_time import CLINIC_TIMEZONE, clinic_today
from app.core.errors import AppError
from app.core.rate_limit import RateLimit
from app.routers.dependencies import DbSession
from app.schemas.availability import Slot, SlotsResponse
from app.schemas.catalogue import ServiceItem, TherapistItem
from app.schemas.fields import IsoDate
from app.schemas.pages import Page, Paging
from app.services import availability, catalogue

MAX_DAYS = 14


class InvalidPeriodError(AppError):
    """422 : période de recherche des plages vide, inversée ou trop longue."""

    status_code = 422
    code = "invalid_period"
    message = f"Demandez de 1 à {MAX_DAYS} jours, dans l'ordre"


router = APIRouter(
    tags=["Information publique"],
    dependencies=[Depends(RateLimit("public", "120/minute", "1200/minute"))],
)


@router.get("/services", summary="Lister les services")
def list_services(session: DbSession, page: Paging) -> Page[ServiceItem]:
    """Services actifs, avec prix, durée et dépôt, en français et en anglais."""
    items, total = catalogue.list_services(session, page.limit, page.offset)
    return Page[ServiceItem](
        items=[ServiceItem.model_validate(item) for item in items], total=total, **page.model_dump()
    )


@router.get("/therapists", summary="Lister les thérapeutes")
def list_therapists(
    session: DbSession,
    page: Paging,
    service: Annotated[uuid.UUID | None, Query(description="Seulement ceux qui l'offrent")] = None,
) -> Page[TherapistItem]:
    """Thérapeutes actifs, éventuellement limités à ceux qui offrent un service."""
    items, total = catalogue.list_therapists(session, service, page.limit, page.offset)
    return Page[TherapistItem](
        items=[TherapistItem.model_validate(item) for item in items],
        total=total,
        **page.model_dump(),
    )


@router.get("/availability", summary="Lister les plages libres")
def list_slots(
    session: DbSession,
    service: uuid.UUID,
    from_day: Annotated[IsoDate, Query(alias="from", description="Premier jour, inclus")],
    to_day: Annotated[IsoDate, Query(alias="to", description="Dernier jour, inclus")],
    therapist: Annotated[uuid.UUID | None, Query(description="Vide : premier disponible")] = None,
) -> SlotsResponse:
    """Au plus 14 jours par demande, de 48 h à 60 jours à l'avance. Heures de Montréal."""
    if not 0 <= (to_day - from_day).days < MAX_DAYS:
        raise InvalidPeriodError
    found = availability.find_slots(
        session,
        catalogue.get_service(session, service),
        therapist,
        earliest(from_day),
        to_day,
        notice=availability.BOOKING_NOTICE,
    )
    return SlotsResponse(
        service_id=service,
        timezone=CLINIC_TIMEZONE.key,
        slots=[Slot(start=s.start, end=s.end, therapist_id=id_) for id_, s in found],
    )


def earliest(day: date) -> date:
    """Premier jour cherché : jamais avant aujourd'hui à la clinique."""
    return max(day, clinic_today())
