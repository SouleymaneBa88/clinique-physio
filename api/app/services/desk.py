"""Actions de l'accueil sur un rendez-vous : arrivée et absence (B-FRD-03)."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Row, select
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_today
from app.core.errors import ConflictError, NotFoundError
from app.models import Appointment, Patient, Room, Service, Therapist
from app.services.appointment_status import change_status
from app.services.audit import Actor, record_access
from app.services.schedule import whole_day

# Délai avant de pouvoir déclarer le patient absent (B-FRD-03).
NO_SHOW_DELAY = timedelta(minutes=15)


class DeskAppointmentNotFoundError(NotFoundError):
    code = "appointment_not_found"
    message = "Rendez-vous introuvable"


class NotTodayError(ConflictError):
    code = "not_today"
    message = "L'arrivée s'enregistre le jour du rendez-vous"


class TooEarlyForNoShowError(ConflictError):
    code = "too_early_for_no_show"
    message = "Le patient ne peut être déclaré absent que 15 minutes après l'heure prévue"


def check_in(session: Session, actor: Actor, appointment_id: uuid.UUID) -> Row:
    """Le patient est arrivé : seulement le jour même."""
    appointment = locked(session, appointment_id)
    today = whole_day(clinic_today())
    if not today.lower <= appointment.during.lower < today.upper:
        raise NotTodayError
    change_status(session, appointment, "checked_in", actor=actor.user_id, role="receptionist")
    return finish(session, actor, appointment, "appointment.check_in")


def mark_no_show(session: Session, actor: Actor, appointment_id: uuid.UUID) -> Row:
    """Le patient n'est pas venu : au plus tôt 15 minutes après l'heure prévue."""
    appointment = locked(session, appointment_id)
    if datetime.now(UTC) < appointment.during.lower + NO_SHOW_DELAY:
        raise TooEarlyForNoShowError
    change_status(session, appointment, "no_show", actor=actor.user_id, role="receptionist")
    return finish(session, actor, appointment, "appointment.no_show")


def locked(session: Session, appointment_id: uuid.UUID) -> Appointment:
    appointment = session.scalar(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    )
    if appointment is None:
        raise DeskAppointmentNotFoundError
    return appointment


def finish(session: Session, actor: Actor, appointment: Appointment, action: str) -> Row:
    record_access(session, actor, action, appointment.patient_id, "appointment", appointment.id)
    session.commit()
    return session.execute(
        select(Appointment, Patient, Therapist, Service, Room)
        .join(Patient, Patient.id == Appointment.patient_id)
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(Room, Room.id == Appointment.room_id)
        .where(Appointment.id == appointment.id)
    ).one()
