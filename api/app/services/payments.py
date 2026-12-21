"""Paiement du dépôt avec Stripe Checkout (B-BKG-04, ADR 0011).

La plage retenue passe à `pending_payment` et le patient part sur la page de Stripe.
Le rendez-vous n'est confirmé que par le webhook signé de Stripe (L2-04), jamais par
le retour du navigateur, qu'un patient pourrait imiter. Un même événement reçu deux fois
n'est traité qu'une fois.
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
from app.services.stripe_client import CheckoutRequest, PaymentGateway, PaymentUnavailableError

# Annulation au moins 24 h avant le début : dépôt remboursé ; après, conservé (RA-B-03).
# Une durée réelle, mesurée en UTC : le changement d'heure ne la raccourcit ni ne l'allonge.
FREE_CANCELLATION = timedelta(hours=24)

# Durée minimale d'une session Stripe Checkout.
CHECKOUT_DURATION = timedelta(minutes=30)
# Un paiement fait à la dernière seconde peut être annoncé un peu après : la plage attend.
WEBHOOK_GRACE = timedelta(minutes=5)

PRODUCT = {"fr": "Dépôt · {service}", "en": "Deposit · {service}"}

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
class CheckoutStart:
    status: str
    checkout_url: str | None


def start_checkout(
    session: Session, actor: Actor, appointment_id: uuid.UUID, gateway: PaymentGateway
) -> CheckoutStart:
    """Ouvre la page de paiement du dépôt, ou rouvre celle déjà créée."""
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

    if appointment.status in ("held", "pending_payment") and appointment.hold_expires_at <= now:
        raise HoldExpiredError
    if appointment.status == "expired":
        raise HoldExpiredError
    if appointment.status == "pending_payment":
        return reopen_checkout(session, appointment, gateway)
    if appointment.status != "held":
        raise NotPayableError

    if appointment.deposit_cents == 0:
        # Rien à payer : le rendez-vous est confirmé tout de suite.
        change_status(session, appointment, "pending_payment", actor=actor.user_id, role="patient")
        change_status(session, appointment, "confirmed", actor=None, role=SYSTEM)
        record_access(session, actor, "payment.none", patient_id, "appointment", appointment.id)
        session.commit()
        return CheckoutStart(status="confirmed", checkout_url=None)

    payment = Payment(
        appointment_id=appointment.id,
        amount_cents=appointment.deposit_cents,
        type="deposit",
        method="stripe",
        status="pending",
    )
    expires_at = now + CHECKOUT_DURATION
    try:
        # Point de sauvegarde : si Stripe ne répond pas, le paiement disparaît et la plage
        # reste retenue.
        with session.begin_nested():
            session.add(payment)
            session.flush()
            checkout = gateway.create_checkout(
                checkout_request(session, actor, appointment, payment, expires_at)
            )
    except IntegrityError as error:
        # Index unique : un dépôt est déjà en cours pour ce rendez-vous.
        raise NotPayableError from error
    payment.stripe_id = checkout.id
    change_status(session, appointment, "pending_payment", actor=actor.user_id, role="patient")
    appointment.hold_expires_at = expires_at + WEBHOOK_GRACE
    record_access(session, actor, "payment.checkout", patient_id, "appointment", appointment.id)
    session.commit()
    return CheckoutStart(status=appointment.status, checkout_url=checkout.url)


def reopen_checkout(
    session: Session, appointment: Appointment, gateway: PaymentGateway
) -> CheckoutStart:
    """Le patient a fermé l'onglet de paiement : la même session Stripe est rouverte."""
    stripe_id = session.scalar(
        select(Payment.stripe_id).where(
            Payment.appointment_id == appointment.id,
            Payment.type == "deposit",
            Payment.status == "pending",
        )
    )
    if stripe_id is None:
        raise NotPayableError
    checkout = gateway.read_checkout(stripe_id)
    if checkout.status != "open" or checkout.url is None:
        raise HoldExpiredError
    return CheckoutStart(status=appointment.status, checkout_url=checkout.url)


def checkout_request(
    session: Session,
    actor: Actor,
    appointment: Appointment,
    payment: Payment,
    expires_at: datetime,
) -> CheckoutRequest:
    language = session.scalar(select(User.language).where(User.id == actor.user_id)) or "fr"
    service = session.get(Service, appointment.service_id)
    web = get_settings().public_web_url.rstrip("/")
    return CheckoutRequest(
        amount_cents=appointment.deposit_cents,
        product_name=PRODUCT[language].format(service=getattr(service, f"name_{language}")),
        language=language,
        # Le retour du navigateur informe seulement ; le webhook confirme.
        success_url=f"{web}/compte?paiement=recu",
        cancel_url=f"{web}/compte?paiement=annule",
        expires_at=expires_at,
        metadata={"appointment_id": str(appointment.id), "payment_id": str(payment.id)},
        idempotency_key=f"deposit-{payment.id}",
    )


# Événements traités ; les autres sont notés puis ignorés.
COMPLETED = "checkout.session.completed"
EXPIRED = "checkout.session.expired"


def handle_event(session: Session, event: dict, gateway: Callable[[], PaymentGateway]) -> bool:
    """Traite un événement Stripe dont la signature a été vérifiée.

    Renvoie False si l'événement était déjà reçu : rien n'est refait. L'événement est noté
    dans la même transaction que son effet : si le traitement échoue, rien n'est gardé et
    Stripe renverra l'événement plus tard.
    """
    event_id, event_type = event.get("id"), event.get("type")
    checkout = (event.get("data") or {}).get("object") or {}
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
        if event_type in (COMPLETED, EXPIRED) and isinstance(checkout.get("id"), str):
            payment = session.scalar(
                select(Payment)
                .where(Payment.stripe_id == checkout["id"], Payment.type == "deposit")
                .with_for_update()
            )
        if payment is None:
            logger.info("événement Stripe ignoré", extra={"event_type": event_type})
        elif event_type == COMPLETED:
            deposit_paid(session, payment, checkout, gateway)
        else:
            checkout_expired(session, payment)

        session.execute(
            update(PaymentEvent)
            .where(PaymentEvent.id == recorded)
            .values(payment_id=payment.id if payment else None, processed_at=func.now())
        )
    session.commit()
    return True


def deposit_paid(
    session: Session, payment: Payment, checkout: dict, gateway: Callable[[], PaymentGateway]
) -> None:
    """Dépôt payé : le rendez-vous est confirmé, ou remboursé si la plage a été libérée."""
    if payment.status == "succeeded":
        return
    if (
        checkout.get("payment_status") != "paid"
        or checkout.get("amount_total") != payment.amount_cents
        or checkout.get("currency") != "cad"
        or not isinstance(checkout.get("payment_intent"), str)
    ):
        # Ne devrait jamais arriver : le montant vient de notre propre demande.
        logger.warning("paiement Stripe inattendu", extra={"payment_id": str(payment.id)})
        return
    payment.status = "succeeded"
    payment.stripe_payment_intent = checkout["payment_intent"]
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


def checkout_expired(session: Session, payment: Payment) -> None:
    """Page de paiement expirée sans paiement : la plage est libérée tout de suite."""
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
    stripe = gateway()
    intent = deposit.stripe_payment_intent
    if intent is None:
        # Dépôt payé avant que le webhook ne note le paiement : Stripe le retrouve.
        intent = stripe.read_checkout(deposit.stripe_id).payment_intent
    if intent is None:
        # Ne devrait pas arriver pour un dépôt payé : rien n'est annulé, on peut réessayer.
        raise PaymentUnavailableError
    result = stripe.refund(intent, deposit.amount_cents, f"refund-{deposit.id}")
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
