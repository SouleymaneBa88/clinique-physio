import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.passwords import verify_password
from app.core.tokens import hash_token, new_access_token, new_token
from app.models import AuditLog, AuthSession, RefreshToken, User

# Durée maximale d'une connexion, même avec une activité continue.
PATIENT_LIFETIME = timedelta(days=7)
STAFF_LIFETIME = timedelta(hours=12)
STAFF_IDLE = timedelta(minutes=15)
# Évite une écriture dans la base à chaque requête.
ACTIVITY_PRECISION = timedelta(minutes=1)


class InvalidCredentialsError(UnauthorizedError):
    code = "invalid_credentials"
    message = "Courriel ou mot de passe incorrect"


class EmailNotVerifiedError(ForbiddenError):
    code = "email_not_verified"
    message = "Adresse courriel non confirmée"


@dataclass(frozen=True)
class Tokens:
    access: str
    refresh: str
    client_app: str
    expires_at: datetime
    mfa_required: bool


def log_in(session: Session, email: str, password: str, client_app: str) -> Tokens:
    user = session.scalar(select(User).where(func.lower(User.email) == email))
    # Le mot de passe est toujours vérifié : la durée ne révèle pas si le compte existe.
    valid = verify_password(password, user.password_hash if user else None)
    if user is None or not valid or not user.is_active:
        record(session, "auth.login_failed", user.id if user else None, client_app)
        session.commit()
        raise InvalidCredentialsError
    if user.email_verified_at is None:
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
    record(session, "auth.login", user.id, client_app, auth_session.id)
    tokens = issue_tokens(session, user, auth_session)
    session.commit()
    return tokens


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
    now = datetime.now(UTC)
    if not user.is_active or auth_session.revoked_at or auth_session.expires_at <= now:
        return False
    return not is_staff(user) or now - auth_session.last_used_at < STAFF_IDLE


def is_staff(user: User) -> bool:
    return user.role != "patient"


def mfa_required(user: User, auth_session: AuthSession) -> bool:
    return is_staff(user) and not auth_session.mfa_verified


def issue_tokens(session: Session, user: User, auth_session: AuthSession) -> Tokens:
    token = new_token()
    session.add(RefreshToken(session_id=auth_session.id, token_hash=hash_token(token)))
    return Tokens(
        access=new_access_token(user.id, auth_session.id),
        refresh=token,
        client_app=auth_session.client_app,
        expires_at=auth_session.expires_at,
        mfa_required=mfa_required(user, auth_session),
    )


def record(
    session: Session,
    action: str,
    user_id: uuid.UUID | None,
    client_app: str,
    session_id: uuid.UUID | None = None,
) -> None:
    session.add(
        AuditLog(
            actor_id=user_id,
            action=action,
            client_app=client_app,
            resource_type="auth_session" if session_id else None,
            resource_id=str(session_id) if session_id else None,
        )
    )
