"""Client de l'API Stripe, appelée en REST (ADR 0012).

Une petite classe, remplaçable dans les tests : la CI n'a jamais besoin de la clé.
Aucune donnée de carte ne passe par l'API : le patient la saisit dans un champ servi par
Stripe (Payment Element), qui l'envoie directement à Stripe.

Utilisé par payments.py. Les tests remplacent get_payment_gateway par un faux client ;
sans STRIPE_SECRET_KEY, le paiement répond 503.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Protocol

import httpx
from fastapi import Depends

from app.core.config import get_settings
from app.core.errors import AppError

TIMEOUT_SECONDS = 15

logger = logging.getLogger(__name__)


class PaymentUnavailableError(AppError):
    status_code = 503
    code = "payment_unavailable"
    message = "Le paiement en ligne est indisponible pour le moment"


@dataclass(frozen=True)
class IntentRequest:
    """Demande de paiement envoyée à Stripe."""

    amount_cents: int
    description: str
    # Identifiants internes, relus par le webhook. Aucune donnée personnelle.
    metadata: dict[str, str]
    # Même clé pour un nouvel essai : Stripe renvoie le même paiement au lieu d'en créer un.
    idempotency_key: str


@dataclass(frozen=True)
class PaymentIntent:
    """Paiement Stripe tel que l'API le relit."""

    id: str
    status: str
    # Remis au navigateur seulement : il permet de payer ce paiement-là, rien d'autre.
    client_secret: str | None = None
    amount_received: int = 0
    currency: str | None = None


@dataclass(frozen=True)
class Refund:
    """Remboursement créé chez Stripe."""

    id: str
    status: str


class PaymentGateway(Protocol):
    """Ce dont payments.py a besoin : créer et relire un paiement, et rembourser. StripeClient et
    le faux client des tests le respectent.
    """

    def create_intent(self, request: IntentRequest) -> PaymentIntent: ...

    def read_intent(self, intent_id: str) -> PaymentIntent: ...

    def refund(self, payment_intent: str, amount_cents: int, idempotency_key: str) -> Refund: ...


def intent_of(body: dict) -> PaymentIntent:
    """Convertit la réponse JSON de Stripe en PaymentIntent."""
    secret, received = body.get("client_secret"), body.get("amount_received")
    return PaymentIntent(
        id=body["id"],
        status=body["status"],
        client_secret=secret if isinstance(secret, str) else None,
        amount_received=received if isinstance(received, int) else 0,
        currency=body.get("currency"),
    )


class StripeClient:
    """Client REST minimal de Stripe, authentifié avec la clé secrète de test."""

    def __init__(self, secret_key: str, api_url: str):
        """secret_key : clé sk_test_ ; api_url : adresse de l'API Stripe (remplaçable en test)."""
        self.secret_key = secret_key
        self.api_url = api_url.rstrip("/")

    def create_intent(self, request: IntentRequest) -> PaymentIntent:
        """Crée le paiement du dépôt en dollars canadiens, par carte, sans redirection."""
        form = {
            "amount": str(request.amount_cents),
            "currency": "cad",
            # Moyens choisis dans le tableau de bord de Stripe, sauf ceux qui quittent la page :
            # la carte (et Link, qui la garde en mémoire chez Stripe).
            "automatic_payment_methods[enabled]": "true",
            "automatic_payment_methods[allow_redirects]": "never",
            "description": request.description,
        }
        for key, value in request.metadata.items():
            form[f"metadata[{key}]"] = value
        body = self.send(
            "POST",
            "/v1/payment_intents",
            data=form,
            headers={"Idempotency-Key": request.idempotency_key},
        )
        return intent_of(body)

    def read_intent(self, intent_id: str) -> PaymentIntent:
        """Relit un paiement chez Stripe pour connaître son état réel."""
        return intent_of(self.send("GET", f"/v1/payment_intents/{intent_id}"))

    def refund(self, payment_intent: str, amount_cents: int, idempotency_key: str) -> Refund:
        """Rembourse tout ou partie d'un paiement ; la clé d'idempotence évite un double
        remboursement.
        """
        body = self.send(
            "POST",
            "/v1/refunds",
            data={"payment_intent": payment_intent, "amount": str(amount_cents)},
            headers={"Idempotency-Key": idempotency_key},
        )
        return Refund(id=body["id"], status=body["status"])

    def send(self, method: str, path: str, **options) -> dict:
        """Requête vers Stripe ; une erreur réseau, un refus ou une réponse inattendue devient
        PaymentUnavailableError (503), journalisée sans le contenu de la réponse.
        """
        try:
            response = httpx.request(
                method,
                self.api_url + path,
                auth=(self.secret_key, ""),
                timeout=TIMEOUT_SECONDS,
                **options,
            )
            response.raise_for_status()
            body = response.json()
            # Toute réponse utile porte un identifiant et un état.
            if not isinstance(body, dict) or "id" not in body or "status" not in body:
                raise ValueError("réponse de Stripe inattendue")
            return body
        # La réponse de Stripe n'est pas recopiée : elle pourrait contenir la requête.
        # Le journal garde seulement le code HTTP et le genre d'erreur.
        except (httpx.HTTPError, ValueError) as error:
            answered = isinstance(error, httpx.HTTPStatusError)
            status = error.response.status_code if answered else None
            # Dans le message : le journal JSON ne reprend pas les champs ajoutés.
            logger.error(
                "paiement indisponible : Stripe a répondu %s (%s)",
                status or "rien",
                type(error).__name__,
            )
            raise PaymentUnavailableError from error


def get_payment_gateway() -> PaymentGateway:
    """Remplacée dans les tests. Sans clé, le paiement répond 503."""
    settings = get_settings()
    if settings.stripe_secret_key is None:
        logger.error("paiement indisponible : STRIPE_SECRET_KEY absente")
        raise PaymentUnavailableError
    return StripeClient(settings.stripe_secret_key.get_secret_value(), settings.stripe_api_url)


def get_gateway_factory() -> Callable[[], PaymentGateway]:
    """Stripe n'est appelé que pour un remboursement : la clé n'est lue qu'à ce moment.

    Sans clé, une annulation sans dépôt à rendre fonctionne donc quand même.
    """
    return get_payment_gateway


GatewayFactory = Annotated[Callable[[], PaymentGateway], Depends(get_gateway_factory)]
