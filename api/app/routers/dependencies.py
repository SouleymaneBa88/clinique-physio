from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.core.config import get_settings
from app.core.database import get_session
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import client_address, valid_address
from app.core.tokens import read_access_token
from app.models import AuthSession, User
from app.services.authentication import FailedAttemptError, authenticate, mfa_required
from app.services.email import EmailSender, get_email_sender

DbSession = Annotated[Session, Depends(get_session)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
Sender = Annotated[EmailSender, Depends(get_email_sender)]


class MfaRequiredError(ForbiddenError):
    code = "mfa_required"
    message = "Second facteur requis"


class UntrustedOriginError(ForbiddenError):
    code = "untrusted_origin"
    message = "Origine non autorisée"


@dataclass(frozen=True)
class Connection:
    user: User
    session: AuthSession

    @property
    def mfa_required(self) -> bool:
        return mfa_required(self.user, self.session)


def get_connection(session: DbSession, credentials: Bearer) -> Connection:
    ids = read_access_token(credentials.credentials) if credentials else None
    if ids is None:
        raise UnauthorizedError
    return Connection(*authenticate(session, *ids))


# Connexion peut-être incomplète : seulement pour lire son état et fournir le second facteur.
CurrentConnection = Annotated[Connection, Depends(get_connection)]


def get_current_user(connection: CurrentConnection) -> User:
    if connection.mfa_required:
        raise MfaRequiredError
    return connection.user


# À utiliser sur toutes les autres routes protégées.
CurrentUser = Annotated[User, Depends(get_current_user)]


def check_origin(request: Request) -> None:
    """Le navigateur joint le témoin tout seul : la demande doit venir de notre site."""
    if request.headers.get("origin") not in get_settings().trusted_origins:
        raise UntrustedOriginError


def visitor_ip(request: Request) -> str | None:
    return valid_address(client_address(request))


@contextmanager
def notify_on_failure(send: EmailSender) -> Iterator[None]:
    """Avertit le titulaire quand un échec vient de bloquer son compte."""
    try:
        yield
    except FailedAttemptError as error:
        if error.notice:
            error.background = BackgroundTask(send, error.notice)
        raise
