"""Mot de passe oublié : lien à usage unique, puis nouveau mot de passe.

Appelé par : POST /auth/forgot-password et /auth/reset-password. Côté web :
web/src/pages/EmailRequestPage.jsx et NewPasswordPage.jsx. Un nouveau mot de passe révoque toutes
les sessions du compte.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.passwords import hash_password, password_problem
from app.models import AuditLog, AuthSession, User
from app.services.authentication import clear_failures
from app.services.email import Email
from app.services.email_links import cancel_links, create_link_token, find_link_owner, use_link
from app.services.email_texts import password_changed_email, reset_password_email


class WeakPasswordError(AppError):
    status_code = 422
    code = "weak_password"

    def __init__(self, message: str) -> None:
        """message : la règle de mot de passe qui n'est pas respectée."""
        self.message = message


def request_reset(session: Session, email: str, ip: str | None = None) -> Email | None:
    """Courriel à envoyer, ou None si aucun compte actif n'a cette adresse."""
    user = session.scalar(select(User).where(func.lower(User.email) == email).with_for_update())
    if user is None or not user.is_active:
        session.rollback()
        return None
    token = create_link_token(session, user, "reset_password")
    session.add(AuditLog(actor_id=user.id, action="auth.password_reset_requested", ip=ip))
    message = reset_password_email(user.email, user.language, token)
    session.commit()
    return message


def reset_password(session: Session, token: str, password: str, ip: str | None = None) -> Email:
    """Change le mot de passe, ferme toutes les sessions et renvoie l'avis au titulaire."""
    owner = find_link_owner(session, token, "reset_password")
    problem = password_problem(password, owner.email)
    if problem:
        # Le lien reste valable : la personne peut choisir un autre mot de passe.
        raise WeakPasswordError(problem)
    session.rollback()
    password_hash = hash_password(password)

    user = use_link(session, token, "reset_password")
    now = datetime.now(UTC)
    user.password_hash = password_hash
    if user.mfa_enabled_at is None:
        # Avec la MFA, ces échecs peuvent être des codes : seul un bon code les efface.
        clear_failures(user)
    # Ouvrir le lien prouve que la personne lit cette boîte de courriel.
    user.email_verified_at = user.email_verified_at or now
    cancel_links(session, user.id, "verify_email")
    # Si le compte avait été volé, le voleur est déconnecté partout.
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    session.add(AuditLog(actor_id=user.id, action="auth.password_reset", ip=ip))
    notice = password_changed_email(user.email, user.language)
    session.commit()
    return notice
