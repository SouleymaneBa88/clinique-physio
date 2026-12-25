"""Limitation de débit, gardée en mémoire : l'API n'a qu'une seule instance.

Un redémarrage remet les compteurs à zéro. Le blocage d'un compte, lui, est dans la base.
"""

import ipaddress
import math
import time

from fastapi import Request, status
from limits import RateLimitItem, parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter

from app.core.config import get_settings
from app.core.errors import AppError

storage = MemoryStorage()
limiter = MovingWindowRateLimiter(storage)
EMAIL_LIMIT = parse("3/hour")


class TooManyRequestsError(AppError):
    """429 avec l'en-tête Retry-After."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "too_many_requests"
    message = "Trop de tentatives, réessayez plus tard"

    def __init__(self, retry_after: int) -> None:
        """retry_after : secondes avant le prochain essai permis."""
        self.headers = {"Retry-After": str(retry_after)}


def hit(limit: RateLimitItem, *key: str) -> None:
    """Compte un essai pour cette clé ; lève TooManyRequestsError si la limite est atteinte."""
    if not limiter.hit(limit, *key):
        reset = limiter.get_window_stats(limit, *key).reset_time
        raise TooManyRequestsError(max(1, math.ceil(reset - time.time())))


def limit_emails(address: str) -> None:
    """Empêche d'inonder une boîte de courriels, que le compte existe ou non."""
    hit(EMAIL_LIMIT, "email", address)


class RateLimit:
    """Dépendance d'une route : une limite par visiteur et une par adresse de connexion.

    Les visiteurs du site partagent l'adresse de Vercel. Leur propre adresse est dans
    X-Forwarded-For, qu'un client direct peut falsifier : la limite par adresse de
    connexion, plus large mais impossible à contourner ainsi, s'applique donc aussi.
    """

    def __init__(self, name: str, per_client: str, per_peer: str) -> None:
        """name : nom de la limite ; per_client : limite par visiteur (X-Forwarded-For) ;
        per_peer : limite par machine connectée. Format « 10/minute ».
        """
        self.name = name
        self.per_client = parse(per_client)
        self.per_peer = parse(per_peer)

    def __call__(self, request: Request) -> None:
        """Dépendance de route : compte l'essai par machine connectée, puis par visiteur."""
        hit(self.per_peer, self.name, "peer", network(peer_address(request)))
        hit(self.per_client, self.name, "client", network(client_address(request)))


def peer_address(request: Request) -> str:
    """Machine réellement connectée à l'hébergeur."""
    if get_settings().environment == "production":
        # Cloudflare, placé devant Render, remplace toujours cet en-tête.
        address = valid_address(request.headers.get("cf-connecting-ip"))
        if address:
            return address
    return request.client.host if request.client else "inconnue"


def client_address(request: Request) -> str:
    """Visiteur annoncé par le relais du site. À titre indicatif, car falsifiable."""
    if get_settings().environment == "production":
        first = request.headers.get("x-forwarded-for", "").split(",")[0]
        address = valid_address(first)
        if address:
            return address
    return peer_address(request)


def valid_address(value: str | None) -> str | None:
    """Adresse IP normalisée, ou None si la valeur n'en est pas une."""
    try:
        return str(ipaddress.ip_address((value or "").strip()))
    except ValueError:
        return None


def network(address: str) -> str:
    """Un abonné IPv6 dispose d'un bloc /64 entier : il compte pour un seul visiteur."""
    if ":" not in address or valid_address(address) is None:
        return address
    return str(ipaddress.ip_network((address.split("%")[0], 64), strict=False))
