import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.rate_limit import RateLimit
from app.routers.dependencies import DbSession
from app.schemas.catalogue import ServiceItem, TherapistItem
from app.schemas.pages import Page, Paging
from app.services import catalogue

router = APIRouter(
    tags=["Information publique"],
    dependencies=[Depends(RateLimit("public", "120/minute", "1200/minute"))],
)


@router.get("/services", summary="Lister les services")
def list_services(session: DbSession, page: Paging) -> Page[ServiceItem]:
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
    items, total = catalogue.list_therapists(session, service, page.limit, page.offset)
    return Page[TherapistItem](
        items=[TherapistItem.model_validate(item) for item in items],
        total=total,
        **page.model_dump(),
    )
