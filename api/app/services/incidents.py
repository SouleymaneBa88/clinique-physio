"""Registre des incidents de confidentialité (B-ADM-05, Loi 25, art. 3.8).

Chaque incident est consigné, même sans risque sérieux, et le registre ne se vide jamais :
la base refuse toute suppression. Un risque élevé demande d'aviser la Commission d'accès
à l'information et les personnes concernées ; l'entrée le rappelle tant que ce n'est pas fait.

Appelé par : app/routers/admin.py (/admin/incidents). Côté web :
web/src/pages/admin/IncidentsPage.jsx.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Incident, User
from app.schemas.privacy import IncidentEntry, IncidentInput
from app.services.audit import Actor, record_access


class IncidentNotFoundError(NotFoundError):
    code = "incident_not_found"
    message = "Incident introuvable"


def list_incidents(session: Session) -> list[IncidentEntry]:
    """Le registre, du plus récemment découvert au plus ancien."""
    rows = session.execute(
        select(Incident, User.email)
        .join(User, User.id == Incident.recorded_by)
        .order_by(Incident.discovered_at.desc())
    ).all()
    return [entry(incident, email) for incident, email in rows]


def create_incident(session: Session, actor: Actor, data: IncidentInput) -> IncidentEntry:
    """Consigne un incident au registre et l'inscrit au journal d'audit."""
    incident = Incident(**data.model_dump(), recorded_by=actor.user_id)
    session.add(incident)
    session.flush()
    record_access(session, actor, "admin.incident_recorded", None, "incident", incident.id)
    session.commit()
    session.refresh(incident)
    return entry(incident, session.get(User, actor.user_id).email)


def update_incident(
    session: Session, actor: Actor, incident_id: uuid.UUID, data: IncidentInput
) -> IncidentEntry:
    """Compléter l'entrée : mesures prises, avis envoyés. L'historique reste dans le journal."""
    incident = session.scalar(select(Incident).where(Incident.id == incident_id).with_for_update())
    if incident is None:
        raise IncidentNotFoundError
    for field, value in data.model_dump().items():
        setattr(incident, field, value)
    incident.updated_at = datetime.now(UTC)
    record_access(session, actor, "admin.incident_updated", None, "incident", incident.id)
    session.commit()
    session.refresh(incident)
    return entry(incident, session.get(User, incident.recorded_by).email)


def entry(incident: Incident, email: str) -> IncidentEntry:
    """Incident tel que l'administration le voit, avec le courriel de la personne qui l'a
    consigné.
    """
    return IncidentEntry(
        id=incident.id,
        occurred_at=incident.occurred_at,
        discovered_at=incident.discovered_at,
        description=incident.description,
        data_categories=incident.data_categories,
        people_affected=incident.people_affected,
        risk_level=incident.risk_level,
        measures=incident.measures,
        cai_notified_at=incident.cai_notified_at,
        people_notified_at=incident.people_notified_at,
        notice_pending=incident.risk_level == "high"
        and (incident.cai_notified_at is None or incident.people_notified_at is None),
        recorded_by_email=email,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
    )
