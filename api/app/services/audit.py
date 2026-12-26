"""Journal d'audit : chaque accès à un dossier et chaque action d'administration y laisse
une ligne, que personne ne peut modifier ni effacer.

Appelé par presque tous les services : record_access pour un dossier, record pour une action. Lu par
reports.py (page Journal de l'administration).
"""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.models import AuditLog


@dataclass(frozen=True)
class Actor:
    """Auteur d'une action : qui, depuis quelle application et quelle adresse."""

    user_id: uuid.UUID
    client_app: str
    ip: str | None


def record_access(
    session: Session,
    actor: Actor,
    action: str,
    patient_id: uuid.UUID | None,
    resource_type: str | None = None,
    resource_id: uuid.UUID | date | None = None,
) -> None:
    """Ajoute une ligne au journal, enregistrée par le commit de l'appelant."""
    session.add(
        AuditLog(
            actor_id=actor.user_id,
            client_app=actor.client_app,
            ip=actor.ip,
            action=action,
            patient_id=patient_id,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
        )
    )
