from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.auth import EmailRequest, MessageResponse, RegisterRequest, VerifyEmailRequest
from app.services import registration
from app.services.email import EmailSender, get_email_sender

router = APIRouter(prefix="/auth", tags=["Identité"])

DbSession = Annotated[Session, Depends(get_session)]
Sender = Annotated[EmailSender, Depends(get_email_sender)]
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
