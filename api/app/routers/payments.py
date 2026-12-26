"""Routes des paiements (/payments) : événements de Stripe reçus par le webhook signé.

Fonctionnalité : B-BKG-04. Le webhook est la seule preuve d'un paiement : il fait passer le rendez-
vous de pending_payment à confirmed (app/services/payments.py, ADR 0012).
"""

import json
from typing import Annotated

from fastapi import APIRouter, Header, Request, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.stripe_signature import verify_signature
from app.routers.dependencies import DbSession
from app.services import payments
from app.services.stripe_client import GatewayFactory

router = APIRouter(prefix="/payments", tags=["Paiements"])


class WebhookUnavailableError(AppError):
    """503 : aucun secret de webhook configuré, l'événement ne peut pas être vérifié."""

    status_code = 503
    code = "webhook_unavailable"
    message = "Le webhook de paiement n'est pas configuré"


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

    `payment_intent.succeeded` confirme le rendez-vous (ou rembourse si la plage a été
    libérée) ; `payment_intent.canceled` libère la plage. Un événement déjà reçu répond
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
