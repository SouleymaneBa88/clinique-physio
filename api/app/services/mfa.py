"""Vérification en deux étapes par code TOTP : configuration, vérification et retrait.
Le secret est chiffré et un même code ne sert qu'une fois.

Appelé par : app/routers/mfa.py. Côté web : web/src/auth/MfaStep.jsx et MfaSettings.jsx. Le secret
est chiffré avec encryption.py (contexte secret_context).
"""

import hmac
import time
from datetime import UTC, datetime, timedelta

import pyotp
from sqlalchemy.orm import Session

from app.core.encryption import decrypt, encrypt
from app.core.errors import ConflictError, ForbiddenError
from app.models import AuthSession, User
from app.services.authentication import (
    FailedAttemptError,
    add_failure,
    clear_failures,
    is_locked,
    is_staff,
    record,
)
from app.services.email import Email
from app.services.email_texts import account_locked_email, mfa_email

ISSUER = "Clinique Physio Mont-Royal"
STEP_SECONDS = 30
SETUP_WINDOW = timedelta(minutes=10)


class InvalidCodeError(FailedAttemptError):
    code = "invalid_code"
    message = "Code incorrect ou déjà utilisé"


class MfaAlreadyEnabledError(ConflictError):
    code = "mfa_already_enabled"
    message = "La vérification en deux étapes est déjà activée"


class MfaNotConfiguredError(ConflictError):
    code = "mfa_not_configured"
    message = "La vérification en deux étapes n'est pas configurée"


class RecentLoginRequiredError(ForbiddenError):
    code = "recent_login_required"
    message = "Connectez-vous de nouveau pour faire ce changement"


class StaffMfaRequiredError(ForbiddenError):
    code = "mfa_mandatory"
    message = "La vérification en deux étapes est obligatoire pour le personnel"


def set_up(session: Session, user: User, auth_session: AuthSession) -> tuple[str, str]:
    """Crée un secret, qui reste inactif jusqu'au premier code correct."""
    lock_user(session, user)
    if user.mfa_enabled_at:
        raise MfaAlreadyEnabledError
    if datetime.now(UTC) - auth_session.created_at > SETUP_WINDOW:
        # Un jeton volé ne suffit pas pour enfermer le titulaire hors de son compte.
        raise RecentLoginRequiredError
    secret = pyotp.random_base32()
    user.mfa_secret_encrypted = encrypt(secret, secret_context(user))
    user.mfa_last_step = None
    uri = pyotp.TOTP(secret).provisioning_uri(user.email, issuer_name=ISSUER)
    session.commit()
    return secret, uri


def verify(
    session: Session, user: User, auth_session: AuthSession, code: str, ip: str | None
) -> Email | None:
    """Valide la session. Le premier code correct active aussi la MFA."""
    check_code(session, user, auth_session, code, ip)
    auth_session.mfa_verified = True
    clear_failures(user)
    notice = None
    if user.mfa_enabled_at is None:
        user.mfa_enabled_at = datetime.now(UTC)
        record(session, "auth.mfa_enabled", user.id, auth_session.client_app, auth_session.id, ip)
        notice = mfa_email(user.email, user.language, enabled=True)
    record(session, "auth.mfa_verified", user.id, auth_session.client_app, auth_session.id, ip)
    session.commit()
    return notice


def disable(
    session: Session, user: User, auth_session: AuthSession, code: str, ip: str | None
) -> Email:
    """Réservé aux patients, pour qui la MFA est facultative."""
    if is_staff(user):
        raise StaffMfaRequiredError
    check_code(session, user, auth_session, code, ip)
    remove_mfa(user)
    clear_failures(user)
    record(session, "auth.mfa_disabled", user.id, auth_session.client_app, auth_session.id, ip)
    notice = mfa_email(user.email, user.language, enabled=False)
    session.commit()
    return notice


def remove_mfa(user: User) -> None:
    """Efface le secret et l'état de la MFA du compte."""
    user.mfa_enabled_at = None
    user.mfa_secret_encrypted = None
    user.mfa_last_step = None


def check_code(
    session: Session, user: User, auth_session: AuthSession, code: str, ip: str | None
) -> None:
    """Accepte un code une seule fois (A3), et compte les échecs avec ceux du mot de passe."""
    lock_user(session, user)
    if user.mfa_secret_encrypted is None:
        raise MfaNotConfiguredError
    step = None
    if not is_locked(user):
        secret = decrypt(user.mfa_secret_encrypted, secret_context(user))
        step = matching_step(secret, code, user.mfa_last_step)
    if step is not None:
        user.mfa_last_step = step
        return

    notice = None
    record(session, "auth.mfa_failed", user.id, auth_session.client_app, auth_session.id, ip)
    if not is_locked(user) and add_failure(user):
        record(session, "auth.account_locked", user.id, auth_session.client_app, ip=ip)
        notice = account_locked_email(user.email, user.language)
    session.commit()
    raise InvalidCodeError(notice)


def matching_step(secret: str, code: str, last_step: int | None) -> int | None:
    """Période du code, ou None s'il est faux ou ancien. Tolère 30 secondes d'écart d'horloge."""
    totp = pyotp.TOTP(secret)
    current = int(time.time()) // STEP_SECONDS
    for step in (current - 1, current, current + 1):
        fresh = last_step is None or step > last_step
        if fresh and hmac.compare_digest(totp.generate_otp(step), code):
            return step
    return None


def lock_user(session: Session, user: User) -> None:
    """Relit le compte et le verrouille : deux essais simultanés passent l'un après l'autre."""
    session.refresh(user, with_for_update=True)


def secret_context(user: User) -> str:
    """Contexte de chiffrement du secret TOTP : le lie à ce compte précis."""
    return f"users.mfa_secret:{user.id}"
