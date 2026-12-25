"""Horaire hebdomadaire et absences d'un thérapeute.

Le thérapeute vient toujours du jeton de connexion, jamais de la requête.

Appelé par : app/routers/therapist.py (/therapist/availability) et app/routers/catalogue.py
(/availability). Côté web : web/src/pages/therapist/AvailabilityPage.jsx ; les plages publiques dans
BookingPage.jsx.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import delete, func, or_, select, true
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Appointment,
    AvailabilityException,
    AvailabilityRule,
    Service,
    Therapist,
    TherapistService,
    User,
)
from app.models.schedule import AWAITING_PAYMENT_STATUSES, RELEASED_STATUSES
from app.schemas.availability import AbsenceRequest, WeeklyPeriod
from app.services.audit import Actor, record_access
from app.services.booking import lock_therapist
from app.services.care import get_therapist
from app.services.slots import MARGIN, Period, free_slots

MAX_ABSENCES = 100
# Réservation au plus 60 jours à l'avance (RA-B-05).
BOOKING_DAYS = 60
# Un patient réserve en ligne au moins 48 h d'avance : les rappels à 48 h et à 24 h
# (B-BKG-08) et la règle d'annulation des 24 h (RA-B-03) s'appliquent alors toujours.
# Décision du projet ; l'accueil n'y est pas tenu (téléphone, sans rendez-vous).
BOOKING_NOTICE = timedelta(hours=48)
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
    """Les plages hebdomadaires du thérapeute connecté et ses absences à venir."""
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
    """Conditions SQL des absences de ce thérapeute qui ne sont pas encore finies."""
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
    """Supprime une absence du thérapeute connecté ; celle d'un collègue reste introuvable."""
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


def find_slots(
    session: Session,
    service: Service,
    therapist_id: uuid.UUID | None,
    first_day: date,
    last_day: date,
    ignore: uuid.UUID | None = None,
    notice: timedelta = timedelta(),
) -> list[tuple[uuid.UUID, Period]]:
    """Plages libres d'un thérapeute, ou de tous ceux qui offrent le service.

    `ignore` : rendez-vous à ne pas compter, celui qu'on reporte. `notice` : délai minimal
    avant le début ; jamais une plage déjà commencée.
    """
    now = datetime.now(UTC)
    last_day = min(last_day, clinic_today() + timedelta(days=BOOKING_DAYS))
    therapist_ids = offering_therapists(session, service.id, therapist_id)
    if not therapist_ids or last_day < first_day:
        return []

    window = Range(
        clinic_datetime(first_day, time()) - MARGIN,
        clinic_datetime(last_day + timedelta(days=1), time()) + MARGIN,
        bounds="[)",
    )
    rules = group(
        session.execute(
            select(AvailabilityRule.therapist_id, AvailabilityRule).where(
                AvailabilityRule.therapist_id.in_(therapist_ids)
            )
        )
    )
    absences = group(
        session.execute(
            select(AvailabilityException.therapist_id, AvailabilityException.during).where(
                AvailabilityException.therapist_id.in_(therapist_ids),
                AvailabilityException.during.overlaps(window),
            )
        )
    )
    appointments = group(
        session.execute(
            select(Appointment.therapist_id, Appointment.during).where(
                Appointment.therapist_id.in_(therapist_ids),
                Appointment.during.overlaps(window),
                Appointment.status.not_in(RELEASED_STATUSES),
                # Une retenue ou un paiement dont le délai est passé ne bloque plus la plage.
                or_(
                    Appointment.status.not_in(AWAITING_PAYMENT_STATUSES),
                    Appointment.hold_expires_at > now,
                ),
                Appointment.id != ignore if ignore else true(),
            )
        )
    )
    slots = [
        (id_, slot)
        for id_ in therapist_ids
        for slot in free_slots(
            rules=rules[id_],
            appointments=[Period(r.lower, r.upper) for r in appointments[id_]],
            absences=[Period(r.lower, r.upper) for r in absences[id_]],
            duration=timedelta(minutes=service.duration_min),
            first_day=first_day,
            last_day=last_day,
            now=now + notice,
        )
    ]
    return sorted(slots, key=lambda item: (item[1].start, item[0]))


def offering_therapists(
    session: Session, service_id: uuid.UUID, therapist_id: uuid.UUID | None
) -> list[uuid.UUID]:
    """Thérapeutes actifs qui offrent ce service, ou seulement celui demandé."""
    query = (
        select(Therapist.id)
        .join(User, User.id == Therapist.user_id)
        .join(TherapistService, TherapistService.therapist_id == Therapist.id)
        .where(User.is_active, TherapistService.service_id == service_id)
    )
    if therapist_id:
        query = query.where(Therapist.id == therapist_id)
    return list(session.scalars(query))


def group(rows: Iterable[tuple[uuid.UUID, Any]]) -> dict[uuid.UUID, list[Any]]:
    """Regroupe des paires (clé, valeur) en dictionnaire de listes."""
    grouped = defaultdict(list)
    for key, value in rows:
        grouped[key].append(value)
    return grouped
