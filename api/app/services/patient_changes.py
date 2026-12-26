"""Report et annulation par le patient (B-BKG-06, RA-B-03).

Annuler au moins 24 h avant le début rend le dépôt payé en ligne ; plus tard, il est gardé
comme frais d'annulation. Les 24 h sont une durée réelle : le changement d'heure ne les
change pas. Reporter n'est possible qu'à 24 h ou plus du rendez-vous, sinon un report
servirait à éviter les frais ; le dépôt suit alors le rendez-vous.

Appelé par : POST /appointments/{id}/cancel et /appointments/{id}/reschedule. Côté web :
web/src/components/AppointmentChange.jsx et web/src/pages/ReschedulePage.jsx. Le remboursement passe
par payments.settle_cancellation.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import Appointment, Patient
from app.services.appointment_status import change_status
from app.services.appointments import check_notice, move
from app.services.audit import Actor, record_access
from app.services.booking import expire_stale_holds
from app.services.payments import Settlement, refund_due, settle_cancellation
from app.services.schedule import AppointmentNotFoundError, NoPatientProfileError
from app.services.stripe_client import PaymentGateway


class NotChangeableError(ConflictError):
    code = "not_changeable"
    message = "Seul un rendez-vous confirmé et pas encore commencé peut changer"


class TooLateToRescheduleError(ConflictError):
    code = "too_late_to_reschedule"
    message = "Moins de 24 h avant le rendez-vous : annulez-le, ou appelez la clinique"


@dataclass(frozen=True)
class Cancelled:
    """Rendez-vous annulé et le sort de son dépôt (remboursé ou gardé comme frais)."""

    appointment: Appointment
    settlement: Settlement


def own_appointment(session: Session, actor: Actor, appointment_id: uuid.UUID) -> Appointment:
    """Son rendez-vous, verrouillé ; 404 pour celui d'un autre, et la tentative est journalisée."""
    patient_id = session.scalar(select(Patient.id).where(Patient.user_id == actor.user_id))
    if patient_id is None:
        raise NoPatientProfileError
    appointment = session.scalar(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    )
    if appointment is None or appointment.patient_id != patient_id:
        if appointment is not None:
            record_access(
                session,
                actor,
                "appointment.change_denied",
                appointment.patient_id,
                "appointment",
                appointment_id,
            )
            session.commit()
        raise AppointmentNotFoundError
    return appointment


def changeable(appointment: Appointment, now: datetime) -> bool:
    """Vrai si le patient peut encore agir sur ce rendez-vous : confirmé et pas encore commencé."""
    return appointment.status == "confirmed" and appointment.during.lower > now


def cancel(
    session: Session,
    actor: Actor,
    appointment_id: uuid.UUID,
    gateway: Callable[[], PaymentGateway],
) -> Cancelled:
    """Annule et règle le dépôt dans la même transaction : tout ou rien."""
    appointment = own_appointment(session, actor, appointment_id)
    now = datetime.now(UTC)
    if not changeable(appointment, now):
        raise NotChangeableError
    # Point de sauvegarde : si Stripe ne répond pas, le rendez-vous reste confirmé.
    with session.begin_nested():
        change_status(
            session, appointment, "cancelled_by_patient", actor=actor.user_id, role="patient"
        )
        settlement = settle_cancellation(
            session,
            appointment,
            refund=refund_due(appointment.during.lower, now),
            gateway=gateway,
        )
    record_access(
        session, actor, "appointment.cancel", appointment.patient_id, "appointment", appointment.id
    )
    session.commit()
    return Cancelled(appointment=appointment, settlement=settlement)


def reschedule(
    session: Session,
    actor: Actor,
    appointment_id: uuid.UUID,
    start: datetime,
    therapist_id: uuid.UUID | None,
) -> Appointment:
    """Vers une plage libre donnée par /availability ; le dépôt déjà payé est gardé."""
    # Enregistré à part : les retenues dépassées libèrent leurs plages avant la recherche.
    expire_stale_holds(session, datetime.now(UTC))
    session.commit()
    appointment = own_appointment(session, actor, appointment_id)
    now = datetime.now(UTC)
    if not changeable(appointment, now):
        raise NotChangeableError
    if not refund_due(appointment.during.lower, now):
        raise TooLateToRescheduleError
    # La nouvelle plage suit la règle de la réservation en ligne : 48 h d'avance.
    check_notice(start)
    move(session, appointment, start, therapist_id)
    record_access(
        session,
        actor,
        "appointment.reschedule",
        appointment.patient_id,
        "appointment",
        appointment.id,
    )
    session.commit()
    return appointment
