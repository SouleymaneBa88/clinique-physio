"""Vérification de l'en-tête Stripe-Signature d'un webhook (L2-04, ADR 0011).

Format : « t=1700000000,v1=<hex>,v1=<hex> ». La signature est le HMAC-SHA256 de
« t.corps » avec le secret du webhook. Le délai refuse un vieil événement rejoué.
"""

import hashlib
import hmac
import time

from app.core.errors import AppError

# Tolérance par défaut de Stripe.
TOLERANCE_SECONDS = 300


class InvalidSignatureError(AppError):
    """L'en-tête Stripe-Signature manque, est mal formé, trop vieux ou faux."""

    status_code = 400
    code = "invalid_signature"
    message = "Signature du webhook invalide"


def verify_signature(
    payload: bytes, header: str | None, secret: str, now: float | None = None
) -> None:
    """Lève InvalidSignatureError sauf si l'une des signatures v1 est bonne et récente."""
    if not header:
        raise InvalidSignatureError
    timestamp = None
    signatures = []
    for part in header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)
    if timestamp is None or not timestamp.isdigit() or not signatures:
        raise InvalidSignatureError
    if abs((now if now is not None else time.time()) - int(timestamp)) > TOLERANCE_SECONDS:
        raise InvalidSignatureError

    expected = hmac.new(
        secret.encode(), timestamp.encode() + b"." + payload, hashlib.sha256
    ).hexdigest()
    # Comparaison en temps constant : la durée ne révèle rien de la bonne signature.
    if not any(hmac.compare_digest(expected, signature) for signature in signatures):
        raise InvalidSignatureError


def sign(payload: bytes, secret: str, timestamp: int) -> str:
    """En-tête tel que Stripe l'enverrait : sert aux tests et aux essais locaux."""
    signature = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={signature}"
