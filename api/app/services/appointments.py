"""Réservation par le patient : retenue d'une plage (B-BKG-01, B-BKG-03, RA-B-04, RA-B-05).

Appelé par : POST /appointments/hold (app/routers/appointments.py). Côté web :
web/src/pages/BookingPage.jsx. Les règles sont ici ; l'insertion protégée contre la double
réservation est dans booking.py.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, and_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session, aliased

from app.core.clinic_time import CLINIC_TIMEZONE, clinic_today
from app.core.errors import AppError, ConflictError
from app.models import Appointment, Patient, Service
from app.models.schedule import AWAITING_PAYMENT_STATUSES
from app.services.audit import Actor, record_access
from app.services.availability import BOOKING_DAYS, BOOKING_NOTICE, find_slots
from app.services.booking import (
    SlotUnavailableError,
    expire_stale_holds,
    hold_slot,
    lock_therapist,
    slot_guard,
)
from app.services.schedule import NoPatientProfileError

MAX_UPCOMING = 3
# Une retenue ou un paiement expiré, même pas encore marqué comme tel, ne compte plus.
ACTIVE_STATUSES = ("held", "pending_payment", "confirmed", "checked_in")


class TooFarAheadError(AppError):
    status_code = 422
    code = "too_far_ahead"
    message = f"Réservez au plus {BOOKING_DAYS} jours à l'avance"


class TooSoonError(AppError):
    status_code = 422
    code = "too_soon"
    message = "Réservez en ligne au moins 48 h d'avance, ou appelez la clinique"


class TooManyAppointmentsError(ConflictError):
    code = "too_many_appointments"
    message = f"Au plus {MAX_UPCOMING} rendez-vous à venir à la fois"


class InitialEvaluationRequiredError(ConflictError):
    code = "initial_evaluation_required"
    message = "Une évaluation initiale doit précéder ce rendez-vous"


def hold(
    session: Session,
    actor: Actor,
    *,
    service: Service,
    therapist_id: uuid.UUID | None,
    start: datetime,
) -> Appointment:
    """Retient une plage libre pendant 10 minutes, ou lève une erreur claire.

    Le patient vient du jeton, jamais de la requête. Sans thérapeute, le premier
    disponible à cette heure est choisi.
    """
    check_not_too_far(start)
    check_notice(start)
    # Enregistré à part : le ménage tient même si cette demande est refusée ensuite.
    expire_stale_holds(session, datetime.now(UTC))
    session.commit()
    # Les demandes d'un même patient passent l'une après l'autre : sinon deux demandes
    # simultanées verraient chacune 2 rendez-vous à venir, et il en aurait 4.
    patient = session.scalar(
        select(Patient).where(Patient.user_id == actor.user_id).with_for_update()
    )
    if patient is None:
        raise NoPatientProfileError
    check_patient_rules(session, patient.id, service, start, datetime.now(UTC))

    if therapist_id is None:
        therapist_id = first_free(session, service, None, start)
    # Vérifiée sous verrou : une demande servie juste avant a pu prendre la plage ou sa marge.
    lock_therapist(session, therapist_id)
    first_free(session, service, therapist_id, start)

    appointment = hold_slot(
        session,
        patient_id=patient.id,
        therapist_id=therapist_id,
        service=service,
        start=start,
        created_by=actor.user_id,
    )
    record_access(session, actor, "appointment.hold", patient.id, "appointment", appointment.id)
    session.commit()
    return appointment


def check_not_too_far(start: datetime) -> None:
    """Refuse un rendez-vous au-delà de l'horizon de réservation (BOOKING_DAYS jours)."""
    if start.astimezone(CLINIC_TIMEZONE).date() > clinic_today() + timedelta(days=BOOKING_DAYS):
        raise TooFarAheadError


def check_notice(start: datetime) -> None:
    """Délai de réservation en ligne (BOOKING_NOTICE) ; l'accueil n'y est pas tenu."""
    if start - datetime.now(UTC) < BOOKING_NOTICE:
        raise TooSoonError


def first_free(
    session: Session,
    service: Service,
    therapist_id: uuid.UUID | None,
    start: datetime,
    ignore: uuid.UUID | None = None,
) -> uuid.UUID:
    """Thérapeute libre à cette heure exacte, selon son horaire, ses absences et ses rendez-vous."""
    day = start.astimezone(CLINIC_TIMEZONE).date()
    for id_, slot in find_slots(session, service, therapist_id, day, day, ignore):
        if slot.start == start:
            return id_
    raise SlotUnavailableError


def check_patient_rules(
    session: Session, patient_id: uuid.UUID, service: Service, start: datetime, now: datetime
) -> None:
    """Règles du patient : au plus MAX_UPCOMING rendez-vous à venir, et une évaluation initiale
    terminée avant tout suivi (RA-B-04).
    """
    upcoming = session.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.patient_id == patient_id,
            still_active(now),
            func.upper(Appointment.during) > now,
        )
    )
    if upcoming >= MAX_UPCOMING:
        raise TooManyAppointmentsError
    if service.is_initial_evaluation:
        return
    # Évaluation faite ou prévue, et terminée avant le début de ce rendez-vous (RA-B-04).
    evaluated = session.scalar(
        select(
            exists().where(
                Appointment.patient_id == patient_id,
                or_(still_active(now), Appointment.status == "completed"),
                func.upper(Appointment.during) <= start,
                Appointment.service_id.in_(select(Service.id).where(Service.is_initial_evaluation)),
            )
        )
    )
    if not evaluated:
        raise InitialEvaluationRequiredError


def check_evaluation_order(session: Session, patient_id: uuid.UUID, now: datetime) -> None:
    """Après un report : chaque suivi à venir reste précédé d'une évaluation (RA-B-04)."""
    evaluation = select(Service.id).where(Service.is_initial_evaluation)
    follow_up = aliased(Appointment)
    orphan = session.scalar(
        select(
            exists().where(
                follow_up.patient_id == patient_id,
                follow_up.service_id.not_in(evaluation),
                follow_up.status.in_(ACTIVE_STATUSES),
                func.upper(follow_up.during) > now,
                ~exists().where(
                    Appointment.patient_id == patient_id,
                    or_(still_active(now), Appointment.status == "completed"),
                    func.upper(Appointment.during) <= func.lower(follow_up.during),
                    Appointment.service_id.in_(evaluation),
                ),
            )
        )
    )
    if orphan:
        raise InitialEvaluationRequiredError


def still_active(now: datetime) -> ColumnElement[bool]:
    """Condition SQL : rendez-vous actif, sans compter une retenue ou un paiement dont le délai
    est passé.
    """
    return and_(
        Appointment.status.in_(ACTIVE_STATUSES),
        or_(
            Appointment.status.not_in(AWAITING_PAYMENT_STATUSES),
            Appointment.hold_expires_at > now,
        ),
    )


def move(
    session: Session,
    appointment: Appointment,
    start: datetime,
    therapist_id: uuid.UUID | None,
) -> None:
    """Déplace un rendez-vous confirmé et verrouillé vers une plage libre (report).

    Mêmes règles qu'une réservation : au plus 60 jours à l'avance, plage libre selon
    l'horaire et les absences, évaluation initiale avant chaque suivi. La salle est
    libérée : elle se réattribue pour la nouvelle heure. Le dépôt suit le rendez-vous.
    """
    check_not_too_far(start)
    # Même ordre de verrous partout : rendez-vous, patient, puis thérapeute.
    session.execute(
        select(Patient.id).where(Patient.id == appointment.patient_id).with_for_update()
    )
    service = session.get_one(Service, appointment.service_id)
    therapist_id = therapist_id or appointment.therapist_id
    lock_therapist(session, therapist_id)
    first_free(session, service, therapist_id, start, ignore=appointment.id)

    # Dans le point de sauvegarde : un report refusé laisse le rendez-vous à sa place.
    with slot_guard(session):
        appointment.therapist_id = therapist_id
        appointment.room_id = None
        length = appointment.during.upper - appointment.during.lower
        appointment.during = Range(start, start + length, bounds="[)")
        session.flush()
        check_evaluation_order(session, appointment.patient_id, datetime.now(UTC))
