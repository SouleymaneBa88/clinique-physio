"""Liens à usage unique envoyés par courriel.

Utilisé par registration.py (vérifier le courriel), password_reset.py (mot de passe oublié) et
admin.py (invitation du personnel). Seule l'empreinte du jeton est gardée en base (table
email_tokens).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.tokens import hash_token, new_token
from app.models import EmailToken, User

LIFETIMES = {
    "verify_email": timedelta(hours=24),
    # Ce lien donne accès au compte : il dure moins longtemps.
    "reset_password": timedelta(minutes=30),
}


class InvalidLinkError(AppError):
    code = "invalid_link"
    message = "Lien invalide ou expiré"


def create_link_token(
    session: Session, user: User, purpose: str, lifetime: timedelta | None = None
) -> str:
    """Prépare un nouveau lien et annule les précédents du même type.

    `lifetime` remplace la durée habituelle : une invitation du personnel dure plus longtemps.
    """
    cancel_links(session, user.id, purpose)
    token = new_token()
    session.add(
        EmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + (lifetime or LIFETIMES[purpose]),
        )
    )
    return token


def cancel_links(session: Session, user_id: uuid.UUID, purpose: str) -> None:
    """Annule les liens encore valides de ce compte pour cet usage : seul le dernier envoyé
    fonctionne.
    """
    session.execute(
        update(EmailToken)
        .where(
            EmailToken.user_id == user_id,
            EmailToken.purpose == purpose,
            EmailToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(UTC))
    )


def find_link_owner(session: Session, token: str, purpose: str) -> User:
    """Titulaire d'un lien encore valable, sans utiliser ce lien."""
    user = session.scalar(
        select(User)
        .join(EmailToken, EmailToken.user_id == User.id)
        .where(*valid_link(token, purpose), User.is_active)
    )
    if user is None:
        raise InvalidLinkError
    return user


def use_link(session: Session, token: str, purpose: str) -> User:
    """Marque le lien comme utilisé et renvoie son titulaire, verrouillé."""
    # Toujours le compte avant ses liens, pour éviter les interblocages.
    owner = select(EmailToken.user_id).where(EmailToken.token_hash == hash_token(token))
    user = session.scalar(
        select(User)
        .where(User.id == owner.scalar_subquery(), User.is_active)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    # Une seule requête vérifie et marque le lien : il ne peut pas servir deux fois.
    used = session.scalar(
        update(EmailToken)
        .where(*valid_link(token, purpose))
        .values(used_at=datetime.now(UTC))
        .returning(EmailToken.id)
    )
    if user is None or used is None:
        session.rollback()
        raise InvalidLinkError
    return user


def valid_link(token: str, purpose: str) -> tuple:
    """Conditions SQL d'un lien utilisable : bon jeton, bon usage, jamais utilisé et non expiré."""
    return (
        EmailToken.token_hash == hash_token(token),
        EmailToken.purpose == purpose,
        EmailToken.used_at.is_(None),
        EmailToken.expires_at > datetime.now(UTC),
    )
