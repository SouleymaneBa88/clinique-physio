"""Client de l'API Stripe, appelée en REST (ADR 0011).

Une petite classe, remplaçable dans les tests : la CI n'a jamais besoin de la clé.
Aucune donnée de carte ne passe par l'API : le patient la saisit sur la page de Stripe.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Protocol

import httpx
from fastapi import Depends

from app.core.config import get_settings
from app.core.errors import AppError

TIMEOUT_SECONDS = 15


class PaymentUnavailableError(AppError):
    status_code = 503
    code = "payment_unavailable"
    message = "Le paiement en ligne est indisponible pour le moment"


@dataclass(frozen=True)
class CheckoutRequest:
    amount_cents: int
    product_name: str
    language: str
    success_url: str
    cancel_url: str
    expires_at: datetime
    # Identifiants internes, relus par le webhook. Aucune donnée personnelle.
    metadata: dict[str, str]
    # Même clé pour un nouvel essai : Stripe renvoie la même session au lieu d'en créer une.
    idempotency_key: str


@dataclass(frozen=True)
class CheckoutSession:
    id: str
    url: str | None
    status: str
    # Paiement créé par la session, une fois payée : c'est lui qu'on rembourse.
    payment_intent: str | None = None


@dataclass(frozen=True)
class Refund:
    id: str
    status: str


class PaymentGateway(Protocol):
    def create_checkout(self, request: CheckoutRequest) -> CheckoutSession: ...

    def read_checkout(self, session_id: str) -> CheckoutSession: ...

    def refund(self, payment_intent: str, amount_cents: int, idempotency_key: str) -> Refund: ...


class StripeClient:
    def __init__(self, secret_key: str, api_url: str):
        self.secret_key = secret_key
        self.api_url = api_url.rstrip("/")

    def create_checkout(self, request: CheckoutRequest) -> CheckoutSession:
        form = {
            "mode": "payment",
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": "cad",
            # Le dépôt se paie en dollars canadiens, sans conversion proposée par Stripe.
            "adaptive_pricing[enabled]": "false",
            "line_items[0][price_data][unit_amount]": str(request.amount_cents),
            "line_items[0][price_data][product_data][name]": request.product_name,
            "locale": request.language,
            "success_url": request.success_url,
            "cancel_url": request.cancel_url,
            "expires_at": str(int(request.expires_at.timestamp())),
        }
        for key, value in request.metadata.items():
            form[f"metadata[{key}]"] = value
            # Recopiées sur le paiement : un remboursement les retrouvera (L2-06).
            form[f"payment_intent_data[metadata][{key}]"] = value
        body = self.send(
            "POST",
            "/v1/checkout/sessions",
            data=form,
            headers={"Idempotency-Key": request.idempotency_key},
        )
        return CheckoutSession(id=body["id"], url=body.get("url"), status=body["status"])

    def read_checkout(self, session_id: str) -> CheckoutSession:
        body = self.send("GET", f"/v1/checkout/sessions/{session_id}")
        intent = body.get("payment_intent")
        return CheckoutSession(
            id=body["id"],
            url=body.get("url"),
            status=body["status"],
            payment_intent=intent if isinstance(intent, str) else None,
        )

    def refund(self, payment_intent: str, amount_cents: int, idempotency_key: str) -> Refund:
        body = self.send(
            "POST",
            "/v1/refunds",
            data={"payment_intent": payment_intent, "amount": str(amount_cents)},
            headers={"Idempotency-Key": idempotency_key},
        )
        return Refund(id=body["id"], status=body["status"])

    def send(self, method: str, path: str, **options) -> dict:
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
        except (httpx.HTTPError, ValueError) as error:
            raise PaymentUnavailableError from error


def get_payment_gateway() -> PaymentGateway:
    """Remplacée dans les tests. Sans clé, le paiement répond 503."""
    settings = get_settings()
    if settings.stripe_secret_key is None:
        raise PaymentUnavailableError
    return StripeClient(settings.stripe_secret_key.get_secret_value(), settings.stripe_api_url)


def get_gateway_factory() -> Callable[[], PaymentGateway]:
    """Stripe n'est appelé que pour un remboursement : la clé n'est lue qu'à ce moment.

    Sans clé, une annulation sans dépôt à rendre fonctionne donc quand même.
    """
    return get_payment_gateway


GatewayFactory = Annotated[Callable[[], PaymentGateway], Depends(get_gateway_factory)]
