"""Horaire hebdomadaire et absences d'un thérapeute.

Le thérapeute vient toujours du jeton de connexion, jamais de la requête.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Appointment, AvailabilityException, AvailabilityRule
from app.schemas.availability import AbsenceRequest, WeeklyPeriod
from app.services.audit import Actor, record_access
from app.services.booking import lock_therapist
from app.services.care import get_therapist

MAX_ABSENCES = 100
UPCOMING_STATUSES = ("pending_payment", "confirmed", "checked_in")


class AbsenceNotFoundError(NotFoundError):
    code = "absence_not_found"
    message = "Absence introuvable"


class TooManyAbsencesError(ConflictError):
    code = "too_many_absences"
    message = "Trop d'absences à venir"


def read_availability(
    session: Session, user_id: uuid.UUID
) -> tuple[list[AvailabilityRule], list[AvailabilityException]]:
    therapist = get_therapist(session, user_id)
    rules = session.scalars(
        select(AvailabilityRule)
        .where(AvailabilityRule.therapist_id == therapist.id)
        .order_by(AvailabilityRule.weekday, AvailabilityRule.start_time)
    )
    absences = session.scalars(
        select(AvailabilityException)
        .where(*upcoming_absences(therapist.id))
        .order_by(func.lower(AvailabilityException.during))
        .limit(MAX_ABSENCES)
    )
    return list(rules), list(absences)


def upcoming_absences(therapist_id: uuid.UUID) -> tuple:
    return (
        AvailabilityException.therapist_id == therapist_id,
        func.upper(AvailabilityException.during) > datetime.now(UTC),
    )


def replace_schedule(session: Session, actor: Actor, periods: list[WeeklyPeriod]) -> None:
    """Remplace tout l'horaire hebdomadaire. Les rendez-vous déjà pris ne changent pas."""
    therapist = get_therapist(session, actor.user_id)
    # Deux enregistrements simultanés passent l'un après l'autre, sans mélanger leurs périodes.
    lock_therapist(session, therapist.id)
    session.execute(delete(AvailabilityRule).where(AvailabilityRule.therapist_id == therapist.id))
    session.add_all(
        AvailabilityRule(therapist_id=therapist.id, **period.model_dump()) for period in periods
    )
    record_access(session, actor, "availability.replace", None, "therapist", therapist.id)
    session.commit()


def add_absence(
    session: Session, actor: Actor, data: AbsenceRequest
) -> tuple[AvailabilityException, int]:
    """Ajoute une absence et compte les rendez-vous à venir qu'elle touche."""
    therapist = get_therapist(session, actor.user_id)
    lock_therapist(session, therapist.id)
    count = select(func.count()).select_from(AvailabilityException)
    if session.scalar(count.where(*upcoming_absences(therapist.id))) >= MAX_ABSENCES:
        raise TooManyAbsencesError
    absence = AvailabilityException(
        therapist_id=therapist.id,
        during=Range(data.start, data.end, bounds="[)"),
        reason=data.reason,
    )
    session.add(absence)
    session.flush()
    to_move = session.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.therapist_id == therapist.id,
            Appointment.status.in_(UPCOMING_STATUSES),
            Appointment.during.overlaps(absence.during),
        )
    )
    record_access(session, actor, "availability.add_absence", None, "absence", absence.id)
    session.commit()
    return absence, to_move or 0


def remove_absence(session: Session, actor: Actor, absence_id: uuid.UUID) -> None:
    therapist = get_therapist(session, actor.user_id)
    removed = session.scalar(
        delete(AvailabilityException)
        .where(
            AvailabilityException.id == absence_id,
            # Sans cette condition, on pourrait supprimer l'absence d'un collègue.
            AvailabilityException.therapist_id == therapist.id,
        )
        .returning(AvailabilityException.id)
    )
    if removed is None:
        raise AbsenceNotFoundError
    record_access(session, actor, "availability.remove_absence", None, "absence", absence_id)
    session.commit()
