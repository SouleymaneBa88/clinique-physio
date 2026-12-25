"""Dépendances communes des routes : session de base, utilisateur connecté, rôle exigé,
origine de la requête et envoi des courriels.

Ces dépendances sont la première barrière d'autorisation : qui est connecté (get_connection), avec
quelle MFA (get_current_user) et quel rôle (require_role). La seconde barrière, la propriété d'une
ressource, est vérifiée dans les services.
"""

from collections.abc import Callable, Iterator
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
from app.services.audit import Actor
from app.services.authentication import FailedAttemptError, authenticate, mfa_required
from app.services.email import EmailSender, get_email_sender

DbSession = Annotated[Session, Depends(get_session)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
Sender = Annotated[EmailSender, Depends(get_email_sender)]


class MfaRequiredError(ForbiddenError):
    """403 : le personnel doit d'abord valider son code de vérification en deux étapes."""

    code = "mfa_required"
    message = "Second facteur requis"


class UntrustedOriginError(ForbiddenError):
    """403 : requête par témoin venue d'un site qui n'est pas celui de la clinique."""

    code = "untrusted_origin"
    message = "Origine non autorisée"


@dataclass(frozen=True)
class Connection:
    """Session de connexion en cours et son compte, relus dans la base à chaque requête."""

    user: User
    session: AuthSession

    @property
    def mfa_required(self) -> bool:
        """Vrai si ce compte doit encore valider sa MFA dans cette session."""
        return mfa_required(self.user, self.session)


def get_connection(session: DbSession, credentials: Bearer) -> Connection:
    """Lit le jeton d'accès Bearer, puis retrouve la session et le compte ; 401 si l'un manque ou
    est révoqué.
    """
    ids = read_access_token(credentials.credentials) if credentials else None
    if ids is None:
        raise UnauthorizedError
    return Connection(*authenticate(session, *ids))


# Connexion peut-être incomplète : seulement pour lire son état et fournir le second facteur.
CurrentConnection = Annotated[Connection, Depends(get_connection)]


def get_current_user(connection: CurrentConnection) -> User:
    """Compte connecté, MFA validée si elle est exigée ; sinon 403 mfa_required."""
    if connection.mfa_required:
        raise MfaRequiredError
    return connection.user


# À utiliser sur toutes les autres routes protégées.
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: str) -> Callable[[User], None]:
    """Dépendance à placer sur un groupe de routes réservé à certains rôles."""

    def check(user: CurrentUser) -> None:
        """Refuse avec 403 un compte dont le rôle n'est pas dans la liste."""
        if user.role not in roles:
            raise ForbiddenError

    return check


def get_actor(user: CurrentUser, connection: CurrentConnection, request: Request) -> Actor:
    """Auteur d'une action pour le journal d'audit : compte, application (web, mobile, bureau) et
    adresse IP.
    """
    return Actor(user.id, connection.session.client_app, visitor_ip(request))


CurrentActor = Annotated[Actor, Depends(get_actor)]


def check_origin(request: Request) -> None:
    """Le navigateur joint le témoin tout seul : la demande doit venir de notre site."""
    if request.headers.get("origin") not in get_settings().trusted_origins:
        raise UntrustedOriginError


def visitor_ip(request: Request) -> str | None:
    """Adresse IP du visiteur pour le journal d'audit, ou None si elle est illisible."""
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
