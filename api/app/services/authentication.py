"""Connexion, sessions, rafraîchissement des jetons et blocage après des échecs répétés.

Appelé par : app/routers/auth.py (connexion, rafraîchissement, déconnexion) et
app/routers/dependencies.py (authenticate, à chaque requête). Côté web :
web/src/auth/AuthProvider.jsx et web/src/api/client.js.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError, UnauthorizedError
from app.core.passwords import verify_password
from app.core.tokens import hash_token, new_access_token, new_token
from app.models import AuditLog, AuthSession, Patient, RefreshToken, Therapist, User
from app.services.email import Email
from app.services.email_texts import account_locked_email

# Durée maximale d'une connexion, même avec une activité continue.
PATIENT_LIFETIME = timedelta(days=7)
STAFF_LIFETIME = timedelta(hours=12)
STAFF_IDLE = timedelta(minutes=15)
# Évite une écriture dans la base à chaque requête.
ACTIVITY_PRECISION = timedelta(minutes=1)
MAX_FAILURES = 5
MAX_LOCK = timedelta(minutes=15)
# Un blocage terminé depuis plus longtemps est oublié.
FAILURE_MEMORY = timedelta(hours=24)


class FailedAttemptError(AppError):
    """Mot de passe ou code refusé."""

    def __init__(self, notice: Email | None = None) -> None:
        """notice : courriel à envoyer au titulaire si cet échec vient de bloquer son compte."""
        # Avis au titulaire, quand cet échec vient de bloquer le compte.
        self.notice = notice


class InvalidCredentialsError(FailedAttemptError, UnauthorizedError):
    code = "invalid_credentials"
    message = "Courriel ou mot de passe incorrect"


class EmailNotVerifiedError(ForbiddenError):
    code = "email_not_verified"
    message = "Adresse courriel non confirmée"


@dataclass(frozen=True)
class Tokens:
    """Jetons remis après une connexion ou un rafraîchissement, et l'état de la MFA."""

    access: str
    refresh: str
    client_app: str
    expires_at: datetime
    mfa_required: bool
    mfa_configured: bool


@dataclass(frozen=True)
class Attempt:
    """Résultat d'une tentative de connexion : compte trouvé, permis ou non, et blocage avant et
    après.
    """

    user: User | None
    allowed: bool
    first_lock: bool
    password_hash: str | None
    previous_lock: datetime | None
    new_lock: datetime | None


def log_in(
    session: Session,
    email: str,
    password: str,
    client_app: str,
    *,
    ip: str | None = None,
) -> Tokens:
    """Vérifie le courriel et le mot de passe, puis ouvre une session.

    Le mot de passe est toujours vérifié pour que la durée ne trahisse rien ; les échecs
    répétés bloquent le compte et le titulaire en est avisé. Le personnel doit encore
    donner son code à deux étapes avant d'accéder à quoi que ce soit."""
    attempt = start_attempt(session, email)
    user = attempt.user
    # Le mot de passe est toujours vérifié : la durée ne révèle ni compte ni blocage.
    valid = verify_password(password, attempt.password_hash)
    if user and valid:
        # Le mot de passe a pu être réinitialisé pendant le calcul : l'ancien ne vaut plus rien.
        session.refresh(user, with_for_update=True)
        valid = user.is_active and user.password_hash == attempt.password_hash
    if user is None or not valid or not attempt.allowed:
        record(session, "auth.login_failed", user.id if user else None, client_app, ip=ip)
        notice = None
        if user and attempt.first_lock:
            record(session, "auth.account_locked", user.id, client_app, ip=ip)
            notice = account_locked_email(user.email, user.language)
        session.commit()
        raise InvalidCredentialsError(notice)
    if user.mfa_enabled_at:
        # Seul le second facteur efface les échecs. Sinon, connaître le mot de passe
        # suffirait pour remettre le compteur à zéro et essayer des codes sans fin.
        user.failed_login_count = max(0, user.failed_login_count - 1)
        if user.locked_until == attempt.new_lock:
            user.locked_until = attempt.previous_lock
    else:
        clear_failures(user)
    if user.email_verified_at is None:
        session.commit()
        # Dit seulement à la personne qui connaît le mot de passe.
        raise EmailNotVerifiedError

    now = datetime.now(UTC)
    auth_session = AuthSession(
        user_id=user.id,
        client_app=client_app,
        mfa_verified=False,
        last_used_at=now,
        expires_at=now + (STAFF_LIFETIME if is_staff(user) else PATIENT_LIFETIME),
    )
    session.add(auth_session)
    user.last_login_at = now
    session.flush()
    record(session, "auth.login", user.id, client_app, auth_session.id, ip)
    tokens = issue_tokens(session, user, auth_session)
    session.commit()
    return tokens


def start_attempt(session: Session, email: str) -> Attempt:
    """Compte la tentative avant de vérifier le mot de passe.

    Des essais simultanés ne peuvent donc pas dépasser la limite. Une connexion réussie
    remet le compteur à zéro.
    """
    user = session.scalar(select(User).where(func.lower(User.email) == email).with_for_update())
    first_lock = False
    allowed = bool(user and user.is_active and not is_locked(user))
    previous_lock = user.locked_until if user else None
    if allowed:
        first_lock = add_failure(user)
    password_hash = user.password_hash if user else None
    new_lock = user.locked_until if user else None
    # Libère le compte et la connexion à la base pendant le calcul, volontairement lent.
    session.commit()
    return Attempt(user, allowed, first_lock, password_hash, previous_lock, new_lock)


def is_locked(user: User) -> bool:
    """Vrai si le compte est bloqué en ce moment après des échecs répétés."""
    return user.locked_until is not None and user.locked_until > datetime.now(UTC)


def add_failure(user: User) -> bool:
    """Compte un échec et bloque au besoin. Vrai si le compte vient d'être bloqué."""
    now = datetime.now(UTC)
    if user.locked_until and now - user.locked_until > FAILURE_MEMORY:
        user.failed_login_count = 0
    user.failed_login_count += 1
    user.locked_until = None
    if user.failed_login_count >= MAX_FAILURES:
        user.locked_until = now + lock_duration(user.failed_login_count)
    return user.failed_login_count == MAX_FAILURES


def clear_failures(user: User) -> None:
    """Remet à zéro les échecs et lève le blocage après une connexion réussie."""
    user.failed_login_count = 0
    user.locked_until = None


def lock_duration(failures: int) -> timedelta:
    """1, 2, 4, 8, puis 15 minutes : jamais définitif, pour ne pas servir à nuire (A8)."""
    return min(timedelta(minutes=2 ** min(failures - MAX_FAILURES, 4)), MAX_LOCK)


def refresh(session: Session, token: str, from_cookie: bool) -> Tokens:
    """Échange un jeton de rafraîchissement contre une nouvelle paire."""
    auth_session = lock_session(session, token, from_cookie)
    if auth_session is None:
        raise UnauthorizedError
    # Lu après le verrou : deux demandes simultanées ne peuvent pas utiliser le même jeton.
    stored = session.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(token))
    ).one()
    user = session.get_one(User, auth_session.user_id)
    if not is_usable(user, auth_session):
        raise UnauthorizedError
    now = datetime.now(UTC)
    if stored.used_at:
        # Le jeton a été copié : impossible de savoir qui est le voleur, la session est fermée.
        auth_session.revoked_at = now
        record(session, "auth.token_reused", user.id, auth_session.client_app, auth_session.id)
        session.commit()
        raise UnauthorizedError
    stored.used_at = now
    auth_session.last_used_at = now
    tokens = issue_tokens(session, user, auth_session)
    session.commit()
    return tokens


def log_out(session: Session, token: str, from_cookie: bool) -> None:
    """Ferme la session du jeton ; sans effet si elle l'est déjà."""
    auth_session = lock_session(session, token, from_cookie)
    if auth_session and auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.now(UTC)
        record(
            session, "auth.logout", auth_session.user_id, auth_session.client_app, auth_session.id
        )
        session.commit()


def authenticate(
    session: Session, user_id: uuid.UUID, session_id: uuid.UUID
) -> tuple[User, AuthSession]:
    """Vérifie dans la base, à chaque requête, que la connexion est toujours permise."""
    row = session.execute(
        select(User, AuthSession)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(User.id == user_id, AuthSession.id == session_id)
    ).one_or_none()
    if row is None or not is_usable(*row):
        raise UnauthorizedError
    user, auth_session = row
    now = datetime.now(UTC)
    if now - auth_session.last_used_at > ACTIVITY_PRECISION:
        auth_session.last_used_at = now
        session.commit()
    return user, auth_session


def lock_session(session: Session, token: str, from_cookie: bool) -> AuthSession | None:
    """Session du jeton. Un jeton du web n'est accepté que dans son témoin, et inversement."""
    owner = select(RefreshToken.session_id).where(RefreshToken.token_hash == hash_token(token))
    auth_session = session.scalar(
        select(AuthSession).where(AuthSession.id == owner.scalar_subquery()).with_for_update()
    )
    if auth_session is None or (auth_session.client_app == "web") != from_cookie:
        return None
    return auth_session


def is_usable(user: User, auth_session: AuthSession) -> bool:
    """Session encore valide : compte actif, session ni révoquée ni expirée, et pour le
    personnel, utilisée il y a moins de 15 minutes.
    """
    now = datetime.now(UTC)
    if not user.is_active or auth_session.revoked_at or auth_session.expires_at <= now:
        return False
    return not is_staff(user) or now - auth_session.last_used_at < STAFF_IDLE


def first_name(session: Session, user: User) -> str | None:
    """Le prénom du dossier patient ou thérapeute ; l'accueil et l'administration n'en ont pas."""
    model = {"patient": Patient, "therapist": Therapist}.get(user.role)
    if model is None:
        return None
    return session.scalar(select(model.first_name).where(model.user_id == user.id))


def is_staff(user: User) -> bool:
    """Vrai pour tout rôle autre que patient : thérapeute, accueil, administrateur."""
    return user.role != "patient"


def mfa_required(user: User, auth_session: AuthSession) -> bool:
    """Obligatoire pour le personnel ; pour un patient, seulement s'il l'a activée."""
    return (is_staff(user) or user.mfa_enabled_at is not None) and not auth_session.mfa_verified


def issue_tokens(session: Session, user: User, auth_session: AuthSession) -> Tokens:
    """Crée un jeton de rafraîchissement (seule son empreinte est gardée) et le jeton d'accès de
    la session.
    """
    token = new_token()
    session.add(RefreshToken(session_id=auth_session.id, token_hash=hash_token(token)))
    return Tokens(
        access=new_access_token(user.id, auth_session.id),
        refresh=token,
        client_app=auth_session.client_app,
        expires_at=auth_session.expires_at,
        mfa_required=mfa_required(user, auth_session),
        mfa_configured=user.mfa_enabled_at is not None,
    )


def record(
    session: Session,
    action: str,
    user_id: uuid.UUID | None,
    client_app: str,
    session_id: uuid.UUID | None = None,
    ip: str | None = None,
) -> None:
    """Écrit une action de connexion au journal d'audit (connexion, échec, blocage, déconnexion)."""
    session.add(
        AuditLog(
            actor_id=user_id,
            action=action,
            client_app=client_app,
            ip=ip,
            resource_type="auth_session" if session_id else None,
            resource_id=str(session_id) if session_id else None,
        )
    )
