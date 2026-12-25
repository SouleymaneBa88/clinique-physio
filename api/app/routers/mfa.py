"""Routes de la vérification en deux étapes (/auth/mfa) : configurer, vérifier, retirer.

Fonctionnalité : B-AUTH-04. Côté web : web/src/auth/MfaStep.jsx (première connexion, code QR) et
web/src/auth/MfaSettings.jsx. Côté bureau : MfaViewModel. Logique : app/services/mfa.py.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status

from app.core.rate_limit import RateLimit
from app.routers.dependencies import (
    CurrentConnection,
    DbSession,
    Sender,
    get_current_user,
    notify_on_failure,
    visitor_ip,
)
from app.schemas.auth import MfaCodeRequest, MfaSetupResponse
from app.services import mfa

router = APIRouter(
    prefix="/auth/mfa",
    tags=["Vérification en deux étapes"],
    dependencies=[Depends(RateLimit("mfa", "10/minute", "60/minute"))],
)


@router.post("/setup", summary="Créer le secret de l'application d'authentification")
def set_up(connection: CurrentConnection, session: DbSession) -> MfaSetupResponse:
    """Possible dans les 10 minutes suivant la connexion. `/verify` termine l'activation."""
    secret, uri = mfa.set_up(session, connection.user, connection.session)
    return MfaSetupResponse(secret=secret, otpauth_uri=uri)


@router.post("/verify", status_code=status.HTTP_204_NO_CONTENT, summary="Fournir le code")
def verify(
    data: MfaCodeRequest,
    connection: CurrentConnection,
    request: Request,
    session: DbSession,
    send: Sender,
    tasks: BackgroundTasks,
) -> None:
    """Les jetons déjà reçus donnent ensuite accès à toute l'application."""
    with notify_on_failure(send):
        notice = mfa.verify(
            session, connection.user, connection.session, data.code, visitor_ip(request)
        )
    if notice:
        tasks.add_task(send, notice)


@router.post(
    "/disable",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Désactiver (patients seulement)",
    dependencies=[Depends(get_current_user)],
)
def disable(
    data: MfaCodeRequest,
    connection: CurrentConnection,
    request: Request,
    session: DbSession,
    send: Sender,
    tasks: BackgroundTasks,
) -> None:
    """Retire la MFA après un code valide ; refusé au personnel, pour qui elle est obligatoire.
    Un courriel avertit le titulaire.
    """
    with notify_on_failure(send):
        notice = mfa.disable(
            session, connection.user, connection.session, data.code, visitor_ip(request)
        )
    tasks.add_task(send, notice)
