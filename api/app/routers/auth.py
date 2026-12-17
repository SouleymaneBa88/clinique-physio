from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response, status

from app.core.errors import UnauthorizedError
from app.core.tokens import ACCESS_LIFETIME
from app.routers.dependencies import CurrentConnection, DbSession, check_origin
from app.schemas.auth import (
    AccountResponse,
    EmailRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.services import authentication, registration
from app.services.authentication import Tokens
from app.services.email import EmailSender, get_email_sender

router = APIRouter(prefix="/auth", tags=["Identité"])

Sender = Annotated[EmailSender, Depends(get_email_sender)]
COOKIE = "refresh_token"
COOKIE_OPTIONS = {
    "path": "/api/v1/auth",
    "httponly": True,
    "secure": True,
    "samesite": "strict",
}
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE, include_in_schema=False)]
CHECK_INBOX = MessageResponse(message="Si l'adresse est valide, un courriel vient d'être envoyé")


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, summary="Créer un compte patient")
def register(
    data: RegisterRequest, session: DbSession, send: Sender, tasks: BackgroundTasks
) -> MessageResponse:
    """La réponse est la même si l'adresse a déjà un compte."""
    tasks.add_task(send, registration.register_patient(session, data))
    return CHECK_INBOX


@router.post(
    "/verify-email", status_code=status.HTTP_204_NO_CONTENT, summary="Confirmer l'adresse courriel"
)
def verify_email(data: VerifyEmailRequest, session: DbSession) -> None:
    registration.verify_email(session, data.token)


@router.post(
    "/resend-verification",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Renvoyer le lien de confirmation",
)
def resend_verification(
    data: EmailRequest, session: DbSession, send: Sender, tasks: BackgroundTasks
) -> MessageResponse:
    message = registration.resend_verification(session, data.email)
    if message:
        tasks.add_task(send, message)
    return CHECK_INBOX


@router.post("/login", response_model_exclude_none=True, summary="Se connecter")
def login(
    data: LoginRequest, request: Request, response: Response, session: DbSession
) -> TokenResponse:
    if data.client_app == "web":
        check_origin(request)
    tokens = authentication.log_in(
        session, data.email, data.password.get_secret_value(), data.client_app
    )
    return send_tokens(response, tokens)


@router.post("/refresh", response_model_exclude_none=True, summary="Renouveler les jetons")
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
    token, from_cookie = read_refresh_token(request, data, cookie)
    if token:
        authentication.log_out(session, token, from_cookie)
    if from_cookie:
        response.delete_cookie(COOKIE, **COOKIE_OPTIONS)


@router.get("/me", summary="Lire son compte")
def me(connection: CurrentConnection) -> AccountResponse:
    user = connection.user
    return AccountResponse(
        email=user.email,
        role=user.role,
        language=user.language,
        mfa_required=connection.mfa_required,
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
    body = TokenResponse(
        access_token=tokens.access,
        expires_in=int(ACCESS_LIFETIME.total_seconds()),
        mfa_required=tokens.mfa_required,
    )
    if tokens.client_app == "web":
        expires = tokens.expires_at.astimezone(UTC)
        response.set_cookie(COOKIE, tokens.refresh, expires=expires, **COOKIE_OPTIONS)
    else:
        body.refresh_token = tokens.refresh
    return body
