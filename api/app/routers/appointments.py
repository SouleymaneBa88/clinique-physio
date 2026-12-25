"""Routes des rendez-vous du patient (/appointments) : réserver, payer le dépôt,
déplacer et annuler.

Fonctionnalités : B-BKG-01 (réserver), B-BKG-03 (retenue de 10 min), B-BKG-04 (dépôt), B-BKG-06
(report et annulation). Côté web : web/src/pages/BookingPage.jsx (retenue),
web/src/pages/HeldStep.jsx (paiement), web/src/pages/ReschedulePage.jsx et
web/src/components/AppointmentChange.jsx (report, annulation). Le patient vient toujours du jeton,
jamais du corps de la requête.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.rate_limit import RateLimit
from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.routers.me import appointment_body
from app.schemas.schedule import (
    CancelResult,
    HeldAppointment,
    HoldRequest,
    PatientAppointment,
    PaymentStarted,
    RescheduleRequest,
)
from app.services import appointments, catalogue, patient_changes, payments, schedule
from app.services.stripe_client import GatewayFactory, PaymentGateway, get_payment_gateway

# Une plage retenue bloque les autres patients : on limite ceux qui en retiendraient en boucle.
HOLD_LIMIT = RateLimit("hold", "10/minute", "300/minute")
# Un report cherche des plages libres ; une annulation peut appeler Stripe.
CHANGE_LIMIT = RateLimit("change", "10/minute", "300/minute")
# Chaque demande appelle Stripe : un patient qui insiste n'épuise pas le quota du compte.
PAY_LIMIT = RateLimit("pay", "20/minute", "300/minute")

Gateway = Annotated[PaymentGateway, Depends(get_payment_gateway)]

router = APIRouter(
    prefix="/appointments",
    tags=["Patient"],
    dependencies=[Depends(require_role("patient"))],
)


@router.post(
    "/hold",
    summary="Retenir une plage pendant 10 minutes",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(HOLD_LIMIT)],
)
def hold(session: DbSession, actor: CurrentActor, request: HoldRequest) -> HeldAppointment:
    """La plage doit être libre selon /availability, au plus 60 jours à l'avance.

    Un nouveau patient commence par une évaluation initiale ; au plus 3 rendez-vous à
    venir à la fois. Le paiement du dépôt confirme ensuite le rendez-vous.
    """
    appointment = appointments.hold(
        session,
        actor,
        service=catalogue.get_service(session, request.service_id),
        therapist_id=request.therapist_id,
        start=request.start,
    )
    return HeldAppointment(
        id=appointment.id,
        start=appointment.during.lower,
        end=appointment.during.upper,
        status=appointment.status,
        hold_expires_at=appointment.hold_expires_at,
        therapist_id=appointment.therapist_id,
        service_id=appointment.service_id,
        price_cents=appointment.price_cents,
        deposit_cents=appointment.deposit_cents,
    )


@router.post(
    "/{appointment_id}/pay",
    summary="Payer le dépôt d'une plage retenue",
    dependencies=[Depends(PAY_LIMIT)],
)
def pay(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor, gateway: Gateway
) -> PaymentStarted:
    """Prépare le paiement par carte du dépôt, ou dit où il en est.

    Première demande : le rendez-vous passe à `pending_payment` et la réponse donne de quoi
    afficher le champ carte de Stripe, jusqu'à `pay_until`, la fin des 10 minutes de la
    retenue. Une fois la carte validée, la même demande relit le paiement chez Stripe et
    répond `confirmed`. Le webhook signé confirme aussi, si le navigateur ne revient pas.
    Sans dépôt, le rendez-vous est confirmé tout de suite. 409 `hold_expired` quand le délai
    est écoulé, 503 `payment_unavailable` si Stripe ne répond pas.
    """
    started = payments.start_payment(session, actor, appointment_id, gateway)
    return PaymentStarted(
        status=started.status,
        client_secret=started.client_secret,
        publishable_key=started.publishable_key,
        pay_until=started.pay_until,
    )


@router.post(
    "/{appointment_id}/cancel",
    summary="Annuler un de ses rendez-vous",
    dependencies=[Depends(CHANGE_LIMIT)],
)
def cancel(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor, gateway: GatewayFactory
) -> CancelResult:
    """Un rendez-vous confirmé, pas encore commencé (RA-B-03).

    Au moins 24 h avant le début, le dépôt payé en ligne est remboursé (Stripe en mode
    test) ; plus tard, il est gardé comme frais d'annulation. 409 `not_changeable` pour un
    autre état ; 503 `payment_unavailable` si Stripe ne répond pas : rien n'est annulé.
    """
    done = patient_changes.cancel(session, actor, appointment_id, gateway)
    return CancelResult(
        status=done.appointment.status,
        deposit=done.settlement.deposit,
        refund_cents=done.settlement.refund_cents,
    )


@router.post(
    "/{appointment_id}/reschedule",
    summary="Reporter un de ses rendez-vous",
    dependencies=[Depends(CHANGE_LIMIT)],
)
def reschedule(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor, request: RescheduleRequest
) -> PatientAppointment:
    """Vers une plage libre donnée par /availability, au moins 24 h avant le rendez-vous.

    Mêmes règles qu'une réservation. Le dépôt déjà payé suit le rendez-vous. 409
    `too_late_to_reschedule` à moins de 24 h, `slot_unavailable` si la plage est prise.
    """
    moved = patient_changes.reschedule(
        session, actor, appointment_id, request.start, request.therapist_id
    )
    return appointment_body(*schedule.patient_appointment(session, actor, moved.id))
