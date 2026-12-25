"""Catalogue public : services actifs, thérapeutes et plages libres.

Appelé par : app/routers/catalogue.py et app/routers/appointments.py. Côté web :
web/src/api/catalogue.js.
"""

import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Service, Therapist, TherapistService, User


class ServiceNotFoundError(NotFoundError):
    code = "service_not_found"
    message = "Service introuvable"


def get_service(session: Session, service_id: uuid.UUID) -> Service:
    """Un service actif ; un service désactivé est introuvable pour le public."""
    service = session.scalar(select(Service).where(Service.id == service_id, Service.is_active))
    if service is None:
        raise ServiceNotFoundError
    return service


def list_services(session: Session, limit: int, offset: int) -> tuple[list[Service], int]:
    # L'évaluation initiale d'abord : c'est par elle qu'un nouveau patient commence.
    """Les services actifs, l'évaluation initiale en tête, par page."""
    query = select(Service).where(Service.is_active)
    order = (Service.is_initial_evaluation.desc(), Service.name_fr, Service.id)
    return fetch_page(session, query.order_by(*order), limit, offset)


def list_therapists(
    session: Session, service_id: uuid.UUID | None, limit: int, offset: int
) -> tuple[list[Therapist], int]:
    """Les thérapeutes actifs, par nom ; seulement ceux qui offrent `service_id` s'il est donné."""
    query = active_therapists()
    if service_id:
        get_service(session, service_id)
        query = query.join(TherapistService).where(TherapistService.service_id == service_id)
    order = (Therapist.last_name, Therapist.first_name, Therapist.id)
    return fetch_page(session, query.order_by(*order), limit, offset)


def active_therapists() -> Select[tuple[Therapist]]:
    """Requête des thérapeutes dont le compte est actif."""
    return select(Therapist).join(User, User.id == Therapist.user_id).where(User.is_active)


def fetch_page[T](
    session: Session, query: Select[tuple[T]], limit: int, offset: int
) -> tuple[list[T], int]:
    """Exécute une requête paginée : les lignes de la page et le nombre total."""
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    return list(session.scalars(query.limit(limit).offset(offset))), total or 0
