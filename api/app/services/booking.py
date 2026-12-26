"""Réservation : retenue d'une plage pendant le paiement, sans double réservation
(ADR 0001), et libération des retenues expirées.

Appelé par : appointments.py (patient) et desk.py (accueil). C'est ici que la contrainte d'exclusion
de PostgreSQL devient une erreur 409.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import Appointment, Service, Therapist
from app.models.schedule import AWAITING_PAYMENT_STATUSES
from app.services.appointment_status import set_actor

HOLD_DURATION = timedelta(minutes=10)
SLOT_CONSTRAINTS = ("ex_appointments_therapist_during", "ex_appointments_room_during")
# Au plus tant de retenues dépassées libérées par demande : la demande reste rapide.
SWEEP_BATCH = 100


class SlotUnavailableError(ConflictError):
    code = "slot_unavailable"
    message = "Plage non disponible"


def hold_slot(
    session: Session,
    *,
    patient_id: uuid.UUID,
    therapist_id: uuid.UUID,
    service: Service,
    start: datetime,
    created_by: uuid.UUID,
    status: str = "held",
) -> Appointment:
    """Retient une plage pendant 10 minutes, ou lève SlotUnavailableError.

    L'accueil réserve directement en `confirmed`, sans délai d'expiration.
    Rien n'est enregistré : l'appelant fait le commit. La contrainte d'exclusion
    garantit qu'aucune autre demande n'obtient la même plage (défi B-D1).
    """
    now = datetime.now(UTC)
    during = Range(start, start + timedelta(minutes=service.duration_min), bounds="[)")
    appointment = Appointment(
        patient_id=patient_id,
        therapist_id=therapist_id,
        service_id=service.id,
        during=during,
        status=status,
        hold_expires_at=now + HOLD_DURATION if status == "held" else None,
        price_cents=service.price_cents,
        deposit_cents=service.deposit_cents,
        created_by=created_by,
    )
    lock_therapist(session, therapist_id)
    expire_old_holds(session, therapist_id, during, now)
    # L'historique est écrit par PostgreSQL, avec cet auteur (migration 0006).
    set_actor(session, created_by)
    with slot_guard(session):
        session.add(appointment)
    return appointment


@contextmanager
def slot_guard(session: Session) -> Iterator[None]:
    """Écrit dans un point de sauvegarde : une plage prise lève SlotUnavailableError
    sans annuler le reste de la transaction."""
    try:
        with session.begin_nested():
            yield
            session.flush()
    except IntegrityError as error:
        if error.orig.diag.constraint_name in SLOT_CONSTRAINTS:
            raise SlotUnavailableError from error
        raise


def lock_therapist(session: Session, therapist_id: uuid.UUID) -> None:
    """Fait passer les réservations d'un même thérapeute une par une.

    La contrainte d'exclusion suffit à garantir la règle. Sans ce verrou, les demandes
    simultanées s'attendraient mutuellement et PostgreSQL devrait les interrompre.
    """
    session.execute(
        select(Therapist.id).where(Therapist.id == therapist_id).with_for_update(key_share=True)
    )


def expire_old_holds(
    session: Session, therapist_id: uuid.UUID, during: Range[datetime], now: datetime
) -> None:
    """Libère les retenues et paiements dépassés qui bloquent encore cette plage."""
    mark_expired(
        session,
        select(Appointment.id).where(
            Appointment.therapist_id == therapist_id,
            Appointment.during.overlaps(during),
            Appointment.status.in_(AWAITING_PAYMENT_STATUSES),
            Appointment.hold_expires_at <= now,
        ),
    )


def expire_stale_holds(session: Session, now: datetime) -> int:
    """Passe à « expired » les retenues et paiements dépassés, toutes plages confondues
    (B-BKG-03).

    Aucune tâche planifiée ne s'en charge : l'API gratuite s'endort. Chaque demande de
    retenue fait donc le ménage. Les lignes déjà prises par une autre demande sont
    sautées : deux ménages simultanés ne s'attendent jamais.
    """
    return mark_expired(
        session,
        select(Appointment.id)
        .where(
            Appointment.status.in_(AWAITING_PAYMENT_STATUSES), Appointment.hold_expires_at <= now
        )
        .order_by(Appointment.hold_expires_at)
        .limit(SWEEP_BATCH)
        .with_for_update(skip_locked=True),
    )


def mark_expired(session: Session, ids: Select) -> int:
    """Expiration faite par le système : l'historique n'a pas d'auteur."""
    set_actor(session, None)
    expired = session.scalars(
        update(Appointment)
        .where(Appointment.id.in_(ids), Appointment.status.in_(AWAITING_PAYMENT_STATUSES))
        .values(status="expired")
        .returning(Appointment.id)
    ).all()
    return len(expired)
