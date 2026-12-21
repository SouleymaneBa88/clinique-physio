import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.rate_limit import RateLimit
from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.schedule import CheckoutStarted, HeldAppointment, HoldRequest
from app.services import appointments, catalogue, payments
from app.services.stripe_client import PaymentGateway, get_payment_gateway

# Une plage retenue bloque les autres patients : on limite ceux qui en retiendraient en boucle.
HOLD_LIMIT = RateLimit("hold", "10/minute", "300/minute")
# Chaque demande appelle Stripe : un patient qui insiste n'épuise pas le quota du compte.
CHECKOUT_LIMIT = RateLimit("checkout", "10/minute", "300/minute")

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
    "/{appointment_id}/checkout",
    summary="Payer le dépôt d'une plage retenue",
    dependencies=[Depends(CHECKOUT_LIMIT)],
)
def checkout(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor, gateway: Gateway
) -> CheckoutStarted:
    """Renvoie la page de paiement Stripe, la même si on la redemande.

    Le rendez-vous passe à `pending_payment` pour 35 minutes ; seul le webhook signé de
    Stripe le confirme. Sans dépôt, il est confirmé tout de suite. 409 `hold_expired`
    quand la plage a été libérée, 503 `payment_unavailable` si Stripe ne répond pas.
    """
    started = payments.start_checkout(session, actor, appointment_id, gateway)
    return CheckoutStarted(status=started.status, checkout_url=started.checkout_url)
