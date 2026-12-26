"""Lecture des horaires, selon le rôle.

Appelé par : /desk/schedule (accueil), /therapist/schedule (thérapeute), /me/appointments (patient).
Côté web : web/src/pages/therapist/SchedulePage.jsx et web/src/pages/AppointmentsPage.jsx ; côté
bureau : ScheduleViewModel.
"""

import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Row, ScalarSelect, Select, func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.models import Appointment, Patient, Payment, Room, Service, Therapist
from app.services.audit import Actor, record_access

# Une plage retenue, non payée ou expirée n'est pas encore un rendez-vous.
UNCONFIRMED_STATUSES = ("held", "pending_payment", "expired")

MAX_DISTANCE = timedelta(days=366 * 2)


class InvalidDayError(AppError):
    status_code = 422
    code = "invalid_day"
    message = "Choisissez un jour à moins de deux ans d'aujourd'hui"


class NoPatientProfileError(ForbiddenError):
    code = "no_patient_profile"
    message = "Ce compte n'a pas de profil de patient"


def desk_schedule(session: Session, actor: Actor, day: date) -> list[Row]:
    """Tous les rendez-vous d'une journée. La consultation est journalisée."""
    rows = session.execute(
        select(Appointment, Patient, Therapist, Service, Room)
        .join(Patient, Patient.id == Appointment.patient_id)
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(Room, Room.id == Appointment.room_id)
        .where(
            Appointment.status.not_in(UNCONFIRMED_STATUSES),
            Appointment.during.overlaps(whole_day(day)),
        )
        .order_by(func.lower(Appointment.during), Therapist.last_name, Appointment.id)
    ).all()
    record_access(session, actor, "desk.schedule_read", None, "day", day)
    session.commit()
    return list(rows)


def therapist_schedule(
    session: Session, actor: Actor, therapist_id: uuid.UUID, day: date
) -> list[Row]:
    """Ses propres rendez-vous d'une journée, sans ceux de ses collègues."""
    rows = session.execute(
        select(Appointment, Patient, Service, Room)
        .join(Patient, Patient.id == Appointment.patient_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(Room, Room.id == Appointment.room_id)
        .where(
            Appointment.therapist_id == therapist_id,
            Appointment.status.not_in(UNCONFIRMED_STATUSES),
            Appointment.during.overlaps(whole_day(day)),
        )
        .order_by(func.lower(Appointment.during), Appointment.id)
    ).all()
    record_access(session, actor, "therapist.schedule_read", None, "day", day)
    session.commit()
    return list(rows)


def whole_day(day: date) -> Range[datetime]:
    """Journée à la clinique ; 23 ou 25 heures les jours de changement d'heure."""
    if abs(day - clinic_today()) > MAX_DISTANCE:
        raise InvalidDayError
    start = clinic_datetime(day, time())
    end = clinic_datetime(day + timedelta(days=1), time())
    return Range(start, end, bounds="[)")


def patient_appointments(
    session: Session, user_id: uuid.UUID, past: bool, limit: int, offset: int
) -> tuple[list[Row], int]:
    """Rendez-vous du patient connecté : le patient vient du jeton, jamais de la requête."""
    patient_id = session.scalar(select(Patient.id).where(Patient.user_id == user_id))
    if patient_id is None:
        raise NoPatientProfileError
    now = datetime.now(UTC)
    start = func.lower(Appointment.during)
    ended = func.upper(Appointment.during) <= now
    query: Select = (
        select(Appointment, Therapist, Service, paid_deposit())
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status.not_in(UNCONFIRMED_STATUSES),
            ended if past else ~ended,
        )
    )
    total = session.scalar(
        select(func.count()).select_from(query.with_only_columns(Appointment.id).subquery())
    )
    # Le plus proche d'abord, dans les deux sens.
    order = start.desc() if past else start
    rows = session.execute(query.order_by(order, Appointment.id).limit(limit).offset(offset))
    return list(rows), total or 0


class AppointmentNotFoundError(NotFoundError):
    code = "appointment_not_found"
    message = "Rendez-vous introuvable"


def patient_appointment(session: Session, actor: Actor, appointment_id: uuid.UUID) -> Row:
    """Un rendez-vous du patient connecté (défi B-D3).

    Le patient vient du jeton et fait partie de la requête : l'identifiant seul ne suffit
    jamais. Même réponse pour un rendez-vous inconnu et pour celui d'un autre patient ;
    une tentative sur celui d'un autre est journalisée.
    """
    patient_id = session.scalar(select(Patient.id).where(Patient.user_id == actor.user_id))
    if patient_id is None:
        raise NoPatientProfileError
    row = session.execute(
        select(Appointment, Therapist, Service, paid_deposit())
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .where(
            Appointment.id == appointment_id,
            Appointment.patient_id == patient_id,
            Appointment.status.not_in(UNCONFIRMED_STATUSES),
        )
    ).one_or_none()
    if row is None:
        owner = session.scalar(
            select(Appointment.patient_id).where(Appointment.id == appointment_id)
        )
        if owner is not None and owner != patient_id:
            record_access(
                session, actor, "appointment.read_denied", owner, "appointment", appointment_id
            )
            session.commit()
        raise AppointmentNotFoundError
    return row


def paid_deposit() -> ScalarSelect:
    """Dépôt payé en ligne pour ce rendez-vous, en cents ; 0 s'il n'y en a pas."""
    return (
        select(func.coalesce(func.sum(Payment.amount_cents), 0))
        .where(
            Payment.appointment_id == Appointment.id,
            Payment.type == "deposit",
            Payment.status == "succeeded",
        )
        .scalar_subquery()
    )
