"""Actions de l'accueil : recherche de patient, réservation au téléphone, report,
annulation (B-FRD-02), arrivée et absence (B-FRD-03).

Appelé par : app/routers/desk.py. Client : l'application de bureau (desktop/Clinique.Core).
"""

import re
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import ColumnElement, Row, and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_today
from app.core.errors import ConflictError, NotFoundError
from app.models import Appointment, Patient, Room, Service, Therapist, User
from app.schemas.schedule import CancelRequest, DeskBookingRequest, RescheduleRequest
from app.services import catalogue
from app.services.appointment_status import change_status, check_creation
from app.services.appointments import (
    check_not_too_far,
    check_patient_rules,
    first_free,
    move,
)
from app.services.audit import Actor, record_access
from app.services.booking import expire_stale_holds, hold_slot, lock_therapist
from app.services.payments import refund_due, settle_cancellation
from app.services.schedule import whole_day
from app.services.stripe_client import PaymentGateway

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


class PatientNotFoundError(NotFoundError):
    code = "patient_not_found"
    message = "Patient introuvable"


class AlreadyStartedError(ConflictError):
    code = "appointment_started"
    message = "Ce rendez-vous a déjà commencé : enregistrez l'arrivée ou l'absence"


class NotReschedulableError(ConflictError):
    code = "not_reschedulable"
    message = "Seul un rendez-vous confirmé peut être reporté"


def search_patients(
    session: Session, actor: Actor, query: str, limit: int, offset: int
) -> tuple[list[Row], int]:
    """Par nom, téléphone (chiffres seulement) ou date de naissance (AAAA-MM-JJ).

    Le texte cherché n'est pas journalisé : c'est souvent un renseignement personnel.
    """
    condition = patient_match(query)
    total = session.scalar(select(func.count()).select_from(Patient).where(condition))
    rows = session.execute(
        select(Patient, User.email)
        .join(User, User.id == Patient.user_id)
        .where(condition)
        .order_by(Patient.last_name, Patient.first_name, Patient.id)
        .limit(limit)
        .offset(offset)
    ).all()
    record_access(session, actor, "desk.patient_search", None, "patient")
    session.commit()
    return list(rows), total


def patient_match(query: str) -> ColumnElement[bool]:
    """Condition SQL de recherche : date de naissance (AAAA-MM-JJ), chiffres d'un téléphone, ou
    chaque mot dans le prénom ou le nom.
    """
    query = query.strip()
    try:
        return Patient.date_of_birth == date.fromisoformat(query)
    except ValueError:
        pass
    digits = re.sub(r"\D", "", query)
    if re.fullmatch(r"[\d\s().+-]+", query) and len(digits) >= 3:
        phone_digits = func.regexp_replace(Patient.phone, r"\D", "", "g")
        return phone_digits.contains(digits, autoescape=True)
    # Chaque mot doit se trouver dans le prénom ou le nom : « anne fict » trouve Anne Fictive.
    return and_(
        *(
            or_(
                Patient.first_name.icontains(word, autoescape=True),
                Patient.last_name.icontains(word, autoescape=True),
            )
            for word in query.split()
        )
    )


def book(session: Session, actor: Actor, data: DeskBookingRequest) -> Row:
    """Réservation au téléphone : confirmée tout de suite, dépôt payé à l'arrivée (RA-B-02).

    Mêmes règles que pour le patient : plage libre, au plus 60 jours à l'avance,
    3 rendez-vous à venir au plus, évaluation initiale d'abord.
    """
    check_creation("confirmed", "receptionist")
    service = catalogue.get_service(session, data.service_id)
    check_not_too_far(data.start)
    expire_stale_holds(session, datetime.now(UTC))
    session.commit()
    patient = session.scalar(select(Patient).where(Patient.id == data.patient_id).with_for_update())
    if patient is None:
        raise PatientNotFoundError
    check_patient_rules(session, patient.id, service, data.start, datetime.now(UTC))

    therapist_id = data.therapist_id or first_free(session, service, None, data.start)
    lock_therapist(session, therapist_id)
    first_free(session, service, therapist_id, data.start)
    appointment = hold_slot(
        session,
        patient_id=patient.id,
        therapist_id=therapist_id,
        service=service,
        start=data.start,
        created_by=actor.user_id,
        status="confirmed",
    )
    return finish(session, actor, appointment, "appointment.book")


def reschedule(
    session: Session, actor: Actor, appointment_id: uuid.UUID, data: RescheduleRequest
) -> Row:
    """Déplace un rendez-vous confirmé, à la demande du patient au téléphone.

    L'accueil peut reporter jusqu'au début du rendez-vous : la règle des 24 h ne vise
    que le patient en ligne, qui pourrait sinon éviter les frais d'annulation.
    """
    appointment = locked(session, appointment_id)
    now = datetime.now(UTC)
    if appointment.status != "confirmed":
        raise NotReschedulableError
    if appointment.during.lower <= now:
        raise AlreadyStartedError
    move(session, appointment, data.start, data.therapist_id)
    return finish(session, actor, appointment, "appointment.reschedule")


def cancel(
    session: Session,
    actor: Actor,
    appointment_id: uuid.UUID,
    data: CancelRequest,
    gateway: Callable[[], PaymentGateway],
) -> Row:
    """Annule à la demande du patient ou de la clinique, avant le début du rendez-vous.

    Le dépôt payé en ligne est remboursé si la clinique annule, ou si le patient annule
    au moins 24 h avant ; sinon il est gardé comme frais d'annulation (RA-B-03).
    """
    appointment = locked(session, appointment_id)
    now = datetime.now(UTC)
    if appointment.during.lower <= now:
        raise AlreadyStartedError
    new_status = f"cancelled_by_{data.requested_by}"
    # Point de sauvegarde : si Stripe ne répond pas, le rendez-vous reste confirmé.
    with session.begin_nested():
        change_status(session, appointment, new_status, actor=actor.user_id, role="receptionist")
        settle_cancellation(
            session,
            appointment,
            refund=data.requested_by == "clinic" or refund_due(appointment.during.lower, now),
            gateway=gateway,
        )
    return finish(session, actor, appointment, "appointment.cancel")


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
    """Rendez-vous verrouillé pour un changement d'état ; 404 s'il n'existe pas."""
    appointment = session.scalar(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    )
    if appointment is None:
        raise DeskAppointmentNotFoundError
    return appointment


def finish(session: Session, actor: Actor, appointment: Appointment, action: str) -> Row:
    """Journalise l'action de l'accueil, valide la transaction et renvoie la ligne mise à jour."""
    record_access(session, actor, action, appointment.patient_id, "appointment", appointment.id)
    session.commit()
    return desk_row(session, appointment.id)


def desk_row(session: Session, appointment_id: uuid.UUID) -> Row:
    """Ligne complète d'un rendez-vous pour l'accueil : patient, thérapeute, service et salle."""
    return session.execute(
        select(Appointment, Patient, Therapist, Service, Room)
        .join(Patient, Patient.id == Appointment.patient_id)
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(Room, Room.id == Appointment.room_id)
        .where(Appointment.id == appointment_id)
    ).one()
