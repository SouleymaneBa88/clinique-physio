"""Routes d'identité (/auth) : inscription, vérification du courriel, connexion,
rafraîchissement, déconnexion et mot de passe oublié.

Fonctionnalités : B-AUTH-01 à B-AUTH-03 et B-AUTH-06. Côté web : web/src/auth/AuthProvider.jsx
(connexion, session, déconnexion), web/src/pages/RegisterPage.jsx, VerifyEmailPage.jsx,
EmailRequestPage.jsx et NewPasswordPage.jsx ; le client web/src/api/client.js appelle /auth/refresh.
Côté mobile : mobile/src/api/session.ts. Côté bureau : desktop/Clinique.Core/Services/ApiClient.cs.

Le web reçoit le jeton de rafraîchissement dans un témoin httpOnly ; le mobile et le bureau le
reçoivent dans le corps de la réponse (ADR 0002).
"""

from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response, status

from app.core.errors import UnauthorizedError
from app.core.rate_limit import RateLimit, limit_emails
from app.core.tokens import ACCESS_LIFETIME
from app.routers.dependencies import (
    CurrentConnection,
    DbSession,
    Sender,
    check_origin,
    notify_on_failure,
    visitor_ip,
)
from app.schemas.auth import (
    AccountResponse,
    EmailRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.services import authentication, password_reset, registration
from app.services.authentication import Tokens

router = APIRouter(prefix="/auth", tags=["Identité"])

COOKIE = "refresh_token"
COOKIE_OPTIONS = {
    "path": "/api/v1/auth",
    "httponly": True,
    "secure": True,
    "samesite": "strict",
}
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE, include_in_schema=False)]
CHECK_INBOX = MessageResponse(message="Si l'adresse est valide, un courriel vient d'être envoyé")


@router.post(
    "/register",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Créer un compte patient",
    dependencies=[Depends(RateLimit("register", "20/hour", "100/hour"))],
)
def register(
    data: RegisterRequest, session: DbSession, send: Sender, tasks: BackgroundTasks
) -> MessageResponse:
    """La réponse est la même si l'adresse a déjà un compte."""
    limit_emails(data.email)
    tasks.add_task(send, registration.register_patient(session, data))
    return CHECK_INBOX


@router.post(
    "/verify-email",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirmer l'adresse courriel",
    dependencies=[Depends(RateLimit("verify", "20/minute", "100/minute"))],
)
def verify_email(data: VerifyEmailRequest, session: DbSession) -> None:
    """Confirme l'adresse avec le jeton reçu par courriel ; le compte peut ensuite se connecter."""
    registration.verify_email(session, data.token)


@router.post(
    "/resend-verification",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Renvoyer le lien de confirmation",
    dependencies=[Depends(RateLimit("resend", "20/hour", "100/hour"))],
)
def resend_verification(
    data: EmailRequest, session: DbSession, send: Sender, tasks: BackgroundTasks
) -> MessageResponse:
    """Renvoie le lien de vérification. Même réponse que le compte existe ou non, pour ne rien
    révéler.
    """
    limit_emails(data.email)
    message = registration.resend_verification(session, data.email)
    if message:
        tasks.add_task(send, message)
    return CHECK_INBOX


@router.post(
    "/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Demander un nouveau mot de passe",
    dependencies=[Depends(RateLimit("forgot", "20/hour", "100/hour"))],
)
def forgot_password(
    data: EmailRequest, request: Request, session: DbSession, send: Sender, tasks: BackgroundTasks
) -> MessageResponse:
    """La réponse est la même si l'adresse n'a pas de compte."""
    limit_emails(data.email)
    message = password_reset.request_reset(session, data.email, visitor_ip(request))
    if message:
        tasks.add_task(send, message)
    return CHECK_INBOX


@router.post(
    "/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Choisir un nouveau mot de passe",
    dependencies=[Depends(RateLimit("reset", "20/hour", "100/hour"))],
)
def reset_password(
    data: ResetPasswordRequest,
    request: Request,
    session: DbSession,
    send: Sender,
    tasks: BackgroundTasks,
) -> None:
    """Ferme toutes les sessions du compte. Il faut ensuite se connecter de nouveau."""
    notice = password_reset.reset_password(
        session, data.token, data.password.get_secret_value(), visitor_ip(request)
    )
    tasks.add_task(send, notice)


@router.post(
    "/login",
    response_model_exclude_none=True,
    summary="Se connecter",
    dependencies=[Depends(RateLimit("login", "10/minute", "60/minute"))],
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    session: DbSession,
    send: Sender,
) -> TokenResponse:
    """Après 5 échecs, le compte est bloqué de 1 à 15 minutes, sans que la réponse le dise."""
    if data.client_app == "web":
        check_origin(request)
    with notify_on_failure(send):
        tokens = authentication.log_in(
            session,
            data.email,
            data.password.get_secret_value(),
            data.client_app,
            ip=visitor_ip(request),
        )
    return send_tokens(response, tokens)


@router.post(
    "/refresh",
    response_model_exclude_none=True,
    summary="Renouveler les jetons",
    dependencies=[Depends(RateLimit("refresh", "60/minute", "300/minute"))],
)
def refresh(
    request: Request,
    response: Response,
    session: DbSession,
    data: RefreshRequest | None = None,
    cookie: RefreshCookie = None,
) -> TokenResponse:
    """Chaque jeton sert une fois. Réutiliser un ancien jeton ferme la session."""
    token, from_cookie = read_refresh_token(request, data, cookie)
    if token is None:
        raise UnauthorizedError
    return send_tokens(response, authentication.refresh(session, token, from_cookie))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Se déconnecter")
def logout(
    request: Request,
    response: Response,
    session: DbSession,
    data: RefreshRequest | None = None,
    cookie: RefreshCookie = None,
) -> None:
    """Révoque la session du jeton de rafraîchissement et efface le témoin du web."""
    token, from_cookie = read_refresh_token(request, data, cookie)
    if token:
        authentication.log_out(session, token, from_cookie)
    if from_cookie:
        response.delete_cookie(COOKIE, **COOKIE_OPTIONS)


@router.get("/me", summary="Lire son compte")
def me(connection: CurrentConnection, session: DbSession) -> AccountResponse:
    """Compte connecté : courriel, prénom, rôle, langue et état de la MFA. Accepte une session
    dont la MFA reste à valider.
    """
    user = connection.user
    return AccountResponse(
        email=user.email,
        first_name=authentication.first_name(session, user),
        role=user.role,
        language=user.language,
        mfa_required=connection.mfa_required,
        mfa_configured=user.mfa_enabled_at is not None,
    )


def read_refresh_token(
    request: Request, data: RefreshRequest | None, cookie: str | None
) -> tuple[str | None, bool]:
    """Renvoie le jeton, et s'il vient du témoin."""
    if data:
        return data.refresh_token, False
    if cookie:
        check_origin(request)
    return cookie, cookie is not None


def send_tokens(response: Response, tokens: Tokens) -> TokenResponse:
    """Réponse de connexion ou de rafraîchissement : jeton de rafraîchissement en témoin pour le
    web, dans le corps pour le mobile et le bureau.
    """
    body = TokenResponse(
        access_token=tokens.access,
        expires_in=int(ACCESS_LIFETIME.total_seconds()),
        mfa_required=tokens.mfa_required,
        mfa_configured=tokens.mfa_configured,
    )
    if tokens.client_app == "web":
        expires = tokens.expires_at.astimezone(UTC)
        response.set_cookie(COOKIE, tokens.refresh, expires=expires, **COOKIE_OPTIONS)
    else:
        body.refresh_token = tokens.refresh
    return body
