"""Paiement du dépôt par carte, dans la page de réservation (B-BKG-04, ADR 0012).

La plage retenue passe à `pending_payment` et le site affiche le champ carte de Stripe.
Le patient doit payer avant la fin des 10 minutes de la retenue (B-BKG-03). Le rendez-vous
n'est confirmé que par Stripe lui-même : son webhook signé (L2-04), ou l'API qui relit le
paiement chez Stripe. Jamais par le navigateur, qu'un patient pourrait imiter. Un même
événement reçu deux fois n'est traité qu'une fois.

Appelé par : POST /appointments/{id}/pay (start_payment, resume_payment), POST /payments/webhook
(handle_event) et patient_changes.py (settle_cancellation). Côté web : web/src/pages/HeldStep.jsx.
Tables : payments et payment_events.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError
from app.models import Appointment, Patient, Payment, PaymentEvent, Service, User
from app.services.appointment_status import SYSTEM, change_status
from app.services.audit import Actor, record_access
from app.services.schedule import AppointmentNotFoundError, NoPatientProfileError
from app.services.stripe_client import (
    IntentRequest,
    PaymentGateway,
    PaymentIntent,
    PaymentUnavailableError,
)

# Annulation au moins 24 h avant le début : dépôt remboursé ; après, conservé (RA-B-03).
# Une durée réelle, mesurée en UTC : le changement d'heure ne la raccourcit ni ne l'allonge.
FREE_CANCELLATION = timedelta(hours=24)

# Le champ carte se ferme à la fin des 10 minutes. Une carte validée à la dernière seconde
# est confirmée un peu après : la plage attend encore ce court instant.
CONFIRMATION_GRACE = timedelta(minutes=2)

DESCRIPTION = {"fr": "Dépôt · {service}", "en": "Deposit · {service}"}

logger = logging.getLogger(__name__)


class HoldExpiredError(ConflictError):
    code = "hold_expired"
    message = "Le délai pour payer est écoulé : la plage a été libérée"


class InvalidEventError(AppError):
    code = "invalid_event"
    message = "Événement Stripe illisible"


class NotPayableError(ConflictError):
    code = "not_payable"
    message = "Ce rendez-vous n'attend pas de paiement"


@dataclass(frozen=True)
class PaymentStart:
    """Ce que la page de paiement reçoit : état, secret du paiement pour Stripe, clé publique et
    heure limite.
    """

    status: str
    client_secret: str | None = None
    publishable_key: str | None = None
    pay_until: datetime | None = None


def start_payment(
    session: Session, actor: Actor, appointment_id: uuid.UUID, gateway: PaymentGateway
) -> PaymentStart:
    """Prépare le paiement du dépôt, ou dit où il en est.

    Appelée une première fois pour afficher le champ carte, puis une fois la carte validée :
    l'API relit alors le paiement chez Stripe et confirme le rendez-vous sans attendre le
    webhook.
    """
    now = datetime.now(UTC)
    patient_id = session.scalar(select(Patient.id).where(Patient.user_id == actor.user_id))
    if patient_id is None:
        raise NoPatientProfileError
    # Le patient fait partie de la requête : le rendez-vous d'un autre est introuvable (B-D3).
    # Le verrou fait passer les demandes d'un même rendez-vous l'une après l'autre.
    appointment = session.scalar(
        select(Appointment)
        .where(Appointment.id == appointment_id, Appointment.patient_id == patient_id)
        .with_for_update()
    )
    if appointment is None:
        raise AppointmentNotFoundError

    if appointment.status == "confirmed":
        return PaymentStart(status="confirmed")
    if appointment.status == "pending_payment":
        return resume_payment(session, appointment, gateway, now)
    if appointment.status != "held":
        raise HoldExpiredError if appointment.status == "expired" else NotPayableError
    if appointment.hold_expires_at <= now:
        raise HoldExpiredError

    if appointment.deposit_cents == 0:
        # Rien à payer : le rendez-vous est confirmé tout de suite.
        change_status(session, appointment, "pending_payment", actor=actor.user_id, role="patient")
        change_status(session, appointment, "confirmed", actor=None, role=SYSTEM)
        record_access(session, actor, "payment.none", patient_id, "appointment", appointment.id)
        session.commit()
        return PaymentStart(status="confirmed")

    key = get_settings().stripe_publishable_key
    if key is None:
        logger.error("paiement indisponible : STRIPE_PUBLISHABLE_KEY absente")
        raise PaymentUnavailableError
    payment = Payment(
        appointment_id=appointment.id,
        amount_cents=appointment.deposit_cents,
        type="deposit",
        method="stripe",
        status="pending",
    )
    try:
        # Point de sauvegarde : si Stripe ne répond pas, le paiement disparaît et la plage
        # reste retenue.
        with session.begin_nested():
            session.add(payment)
            session.flush()
            intent = gateway.create_intent(intent_request(session, actor, appointment, payment))
    except IntegrityError as error:
        # Index unique : un dépôt est déjà en cours pour ce rendez-vous.
        raise NotPayableError from error
    payment.stripe_id = intent.id
    payment.stripe_payment_intent = intent.id
    pay_until = appointment.hold_expires_at
    change_status(session, appointment, "pending_payment", actor=actor.user_id, role="patient")
    # Toujours les 10 minutes de la retenue : seul le court délai de confirmation s'ajoute.
    appointment.hold_expires_at = pay_until + CONFIRMATION_GRACE
    record_access(session, actor, "payment.start", patient_id, "appointment", appointment.id)
    session.commit()
    return PaymentStart(
        status="pending_payment",
        client_secret=intent.client_secret,
        publishable_key=key,
        pay_until=pay_until,
    )


def resume_payment(
    session: Session, appointment: Appointment, gateway: PaymentGateway, now: datetime
) -> PaymentStart:
    """Paiement déjà commencé : confirmé s'il est payé chez Stripe, sinon le même est rendu."""
    payment = session.scalar(
        select(Payment)
        .where(
            Payment.appointment_id == appointment.id,
            Payment.type == "deposit",
            Payment.status == "pending",
        )
        .with_for_update()
    )
    if payment is None or payment.stripe_id is None:
        raise NotPayableError
    intent = gateway.read_intent(payment.stripe_id)
    if intent.status == "succeeded":
        deposit_paid(session, payment, intent, lambda: gateway)
        session.commit()
        if appointment.status != "confirmed":
            raise HoldExpiredError
        return PaymentStart(status="confirmed")
    pay_until = appointment.hold_expires_at - CONFIRMATION_GRACE
    if pay_until <= now or intent.client_secret is None:
        raise HoldExpiredError
    return PaymentStart(
        status="pending_payment",
        client_secret=intent.client_secret,
        publishable_key=get_settings().stripe_publishable_key,
        pay_until=pay_until,
    )


def intent_request(
    session: Session, actor: Actor, appointment: Appointment, payment: Payment
) -> IntentRequest:
    """Demande de paiement Stripe pour le dépôt, avec une clé d'idempotence tirée du paiement."""
    language = session.scalar(select(User.language).where(User.id == actor.user_id)) or "fr"
    service = session.get(Service, appointment.service_id)
    return IntentRequest(
        amount_cents=appointment.deposit_cents,
        description=DESCRIPTION[language].format(service=getattr(service, f"name_{language}")),
        metadata={"appointment_id": str(appointment.id), "payment_id": str(payment.id)},
        idempotency_key=f"deposit-{payment.id}",
    )


# Événements traités ; les autres sont notés puis ignorés.
SUCCEEDED = "payment_intent.succeeded"
CANCELED = "payment_intent.canceled"


def handle_event(session: Session, event: dict, gateway: Callable[[], PaymentGateway]) -> bool:
    """Traite un événement Stripe dont la signature a été vérifiée.

    Renvoie False si l'événement était déjà reçu : rien n'est refait. L'événement est noté
    dans la même transaction que son effet : si le traitement échoue, rien n'est gardé et
    Stripe renverra l'événement plus tard.
    """
    event_id, event_type = event.get("id"), event.get("type")
    body = (event.get("data") or {}).get("object") or {}
    if not isinstance(event_id, str) or not isinstance(event_type, str):
        raise InvalidEventError
    # Point de sauvegarde : si le traitement échoue, l'événement n'est pas noté non plus.
    with session.begin_nested():
        # Deux envois simultanés du même événement : le second attend le premier, puis
        # rencontre l'identifiant déjà noté.
        recorded = session.scalar(
            insert(PaymentEvent)
            .values(stripe_event_id=event_id, type=event_type)
            .on_conflict_do_nothing(index_elements=["stripe_event_id"])
            .returning(PaymentEvent.id)
        )
        if recorded is None:
            return False

        payment = None
        if event_type in (SUCCEEDED, CANCELED) and isinstance(body.get("id"), str):
            payment = session.scalar(
                select(Payment)
                .where(Payment.stripe_id == body["id"], Payment.type == "deposit")
                .with_for_update()
            )
        if payment is None:
            logger.info("événement Stripe ignoré", extra={"event_type": event_type})
        elif event_type == SUCCEEDED:
            received = body.get("amount_received")
            intent = PaymentIntent(
                id=body["id"],
                status=str(body.get("status")),
                amount_received=received if isinstance(received, int) else 0,
                currency=body.get("currency"),
            )
            deposit_paid(session, payment, intent, gateway)
        else:
            payment_canceled(session, payment)

        session.execute(
            update(PaymentEvent)
            .where(PaymentEvent.id == recorded)
            .values(payment_id=payment.id if payment else None, processed_at=func.now())
        )
    session.commit()
    return True


def deposit_paid(
    session: Session,
    payment: Payment,
    intent: PaymentIntent,
    gateway: Callable[[], PaymentGateway],
) -> None:
    """Dépôt payé : le rendez-vous est confirmé, ou remboursé si la plage a été libérée."""
    if payment.status == "succeeded":
        return
    if (
        intent.status != "succeeded"
        or intent.amount_received != payment.amount_cents
        or intent.currency != "cad"
    ):
        # Ne devrait jamais arriver : le montant vient de notre propre demande.
        logger.warning("paiement Stripe inattendu", extra={"payment_id": str(payment.id)})
        return
    payment.status = "succeeded"
    payment.stripe_payment_intent = intent.id
    appointment = session.scalar(
        select(Appointment).where(Appointment.id == payment.appointment_id).with_for_update()
    )
    if appointment.status == "pending_payment":
        # Pas encore libéré : personne n'a pu reprendre la plage (contrainte d'exclusion).
        change_status(session, appointment, "confirmed", actor=None, role=SYSTEM)
        return

    # Paiement arrivé après la libération de la plage : le patient est remboursé.
    refund_deposit(session, payment, gateway)
    logger.warning("dépôt remboursé : plage déjà libérée", extra={"payment_id": str(payment.id)})


def payment_canceled(session: Session, payment: Payment) -> None:
    """Paiement annulé chez Stripe : la plage est libérée tout de suite."""
    if payment.status != "pending":
        return
    payment.status = "failed"
    appointment = session.scalar(
        select(Appointment).where(Appointment.id == payment.appointment_id).with_for_update()
    )
    if appointment.status == "pending_payment":
        change_status(session, appointment, "expired", actor=None, role=SYSTEM)


def refund_due(start: datetime, now: datetime) -> bool:
    """Vrai si une annulation par le patient à cet instant rend le dépôt (RA-B-03).

    Calcul en UTC : entre deux heures du même fuseau, Python soustrait l'heure affichée et
    se tromperait d'une heure autour d'un changement d'heure.
    """
    return start.astimezone(UTC) - now.astimezone(UTC) >= FREE_CANCELLATION


@dataclass(frozen=True)
class Settlement:
    """Ce que devient le dépôt d'un rendez-vous annulé."""

    deposit: str  # none, refunded ou kept
    refund_cents: int = 0


def settle_cancellation(
    session: Session,
    appointment: Appointment,
    *,
    refund: bool,
    gateway: Callable[[], PaymentGateway],
) -> Settlement:
    """Rembourse le dépôt payé en ligne, ou le garde comme frais d'annulation.

    Appeler avec le rendez-vous verrouillé, avant le commit : si Stripe ne répond pas,
    l'annulation n'a pas lieu et le patient peut réessayer. La clé d'idempotence empêche
    Stripe de rembourser deux fois, l'index unique empêche deux lignes de remboursement.
    """
    deposits = session.scalars(
        select(Payment)
        .where(Payment.appointment_id == appointment.id, Payment.type == "deposit")
        .with_for_update()
    ).all()
    for pending in (p for p in deposits if p.status == "pending"):
        # Page de paiement encore ouverte : un paiement tardif sera remboursé par le webhook.
        pending.status = "failed"
    paid = next((p for p in deposits if p.status == "succeeded"), None)
    if paid is None:
        return Settlement(deposit="none")
    if not refund:
        return Settlement(deposit="kept")
    already = session.scalar(
        select(Payment.amount_cents).where(
            Payment.appointment_id == appointment.id,
            Payment.type == "refund",
            Payment.status.in_(("pending", "succeeded")),
        )
    )
    if already is None:
        refund_deposit(session, paid, gateway)
    return Settlement(deposit="refunded", refund_cents=paid.amount_cents)


def refund_deposit(
    session: Session, deposit: Payment, gateway: Callable[[], PaymentGateway]
) -> None:
    """Rend tout le dépôt sur la carte du patient (Stripe en mode test)."""
    # Le paiement Stripe du dépôt : noté à sa création, c'est aussi son identifiant.
    intent = deposit.stripe_payment_intent or deposit.stripe_id
    if intent is None or not intent.startswith("pi_"):
        # Ne devrait pas arriver pour un dépôt payé : rien n'est annulé, on peut réessayer.
        logger.error(
            "remboursement impossible : dépôt sans paiement Stripe",
            extra={"payment_id": str(deposit.id)},
        )
        raise PaymentUnavailableError
    result = gateway().refund(intent, deposit.amount_cents, f"refund-{deposit.id}")
    session.add(
        Payment(
            appointment_id=deposit.appointment_id,
            amount_cents=deposit.amount_cents,
            type="refund",
            method="stripe",
            status="succeeded" if result.status == "succeeded" else "pending",
            stripe_id=result.id,
        )
    )
