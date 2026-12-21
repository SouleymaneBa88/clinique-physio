import json
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.stripe_signature import verify_signature
from app.routers.dependencies import DbSession
from app.services import payments
from app.services.stripe_client import PaymentGateway, get_payment_gateway

router = APIRouter(prefix="/payments", tags=["Paiements"])


class WebhookUnavailableError(AppError):
    status_code = 503
    code = "webhook_unavailable"
    message = "Le webhook de paiement n'est pas configuré"


def get_gateway_factory() -> Callable[[], PaymentGateway]:
    """Stripe n'est appelé que pour un remboursement : la clé n'est lue qu'à ce moment."""
    return get_payment_gateway


GatewayFactory = Annotated[Callable[[], PaymentGateway], Depends(get_gateway_factory)]


@router.post(
    "/webhook",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Recevoir un événement de Stripe",
    responses={400: {"description": "Signature absente, fausse ou trop ancienne"}},
)
async def stripe_webhook(
    request: Request,
    session: DbSession,
    gateway: GatewayFactory,
    stripe_signature: Annotated[str | None, Header()] = None,
) -> None:
    """Appelée par Stripe seulement : aucune connexion, mais une signature obligatoire.

    `checkout.session.completed` confirme le rendez-vous (ou rembourse si la plage a été
    libérée) ; `checkout.session.expired` libère la plage. Un événement déjà reçu répond
    204 sans rien refaire.
    """
    secret = get_settings().stripe_webhook_secret
    if secret is None:
        raise WebhookUnavailableError
    # Le corps exact, octet pour octet : c'est lui qui est signé.
    payload = await request.body()
    verify_signature(payload, stripe_signature, secret.get_secret_value())
    try:
        event = json.loads(payload)
    except ValueError as error:
        raise payments.InvalidEventError from error
    if not isinstance(event, dict):
        raise payments.InvalidEventError
    # Base de données synchrone : hors de la boucle d'événements.
    await run_in_threadpool(payments.handle_event, session, event, gateway)
