"""Jetons d'accès JWT de courte durée et jetons aléatoires de rafraîchissement et de lien."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings

ACCESS_LIFETIME = timedelta(minutes=10)
ALGORITHM = "HS256"
ISSUER = "clinique-api"


def new_token() -> str:
    """Jeton aléatoire de 256 bits, impossible à deviner."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Empreinte SHA-256 d'un jeton aléatoire, seule forme gardée en base."""
    # SHA-256 suffit : contrairement à un mot de passe, le jeton est déjà aléatoire.
    return hashlib.sha256(token.encode()).hexdigest()


def new_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    """JWT d'accès de 10 minutes : compte (sub) et session (sid), sans rôle ni donnée
    personnelle.
    """
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": ISSUER,
        "iat": now,
        "exp": now + ACCESS_LIFETIME,
    }
    return jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def read_access_token(token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Renvoie le compte et la session, ou None si le jeton est faux ou expiré."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            # L'algorithme vient de l'API, jamais de l'en-tête du jeton (menace A4).
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["sub", "sid", "iss", "exp"]},
        )
        return uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        return None
