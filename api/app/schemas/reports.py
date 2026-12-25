"""Tableau de bord de l'administration : rapports (B-ADM-02) et journal d'audit (B-ADM-03)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class WeekCount(BaseModel):
    """Nombre de rendez-vous réservés dans une semaine."""

    week_start: date = Field(description="Lundi de la semaine, heure de Montréal")
    appointments: int


class TherapistOccupation(BaseModel):
    """Occupation d'un thérapeute : minutes réservées sur minutes offertes."""

    therapist_id: uuid.UUID
    first_name: str
    last_name: str
    booked_minutes: int
    offered_minutes: int = Field(description="Heures de disponibilité, moins les absences")
    rate: float | None = Field(description="De 0 à 1 ; vide sans disponibilité offerte")


class Revenue(BaseModel):
    """Paiements réussis de la période, en cents."""

    deposits_cents: int
    clinic_payments_cents: int = Field(description="Soldes et frais encaissés à la clinique")
    refunds_cents: int
    net_cents: int


class ActivityReport(BaseModel):
    """Données agrégées seulement : aucun nom ni identifiant de patient (B-ADM-02)."""

    start: date
    end: date
    appointments: int = Field(
        description="Rendez-vous pris : confirmés, arrivés, terminés, absences"
    )
    previous_appointments: int = Field(description="Même durée, juste avant la période")
    cancellations: int
    late_cancellations: int = Field(description="Annulés par le patient à moins de 24 h")
    no_shows: int
    cancellation_rate: float | None
    no_show_rate: float | None
    occupation_rate: float | None
    weeks: list[WeekCount]
    therapists: list[TherapistOccupation]
    revenue: Revenue


class AuditEntry(BaseModel):
    """Une ligne du journal, sans contenu clinique (B-ADM-03)."""

    id: int
    created_at: datetime
    actor_id: uuid.UUID | None
    actor_email: str | None = Field(description="Vide pour une action du système")
    actor_role: str | None
    action: str
    patient_id: uuid.UUID | None
    resource_type: str | None
    client_app: str | None
    ip: str | None
    unusual: bool = Field(description="Fait partie d'un accès inhabituel")


class UnusualAccess(BaseModel):
    """Un membre du personnel qui ouvre beaucoup de dossiers en peu de temps."""

    actor_id: uuid.UUID
    actor_email: str
    actor_role: str
    records: int = Field(description="Dossiers différents ouverts")
    started_at: datetime
    ended_at: datetime


class AuditActions(BaseModel):
    """Réponse de GET /admin/audit/actions."""

    actions: list[str]
