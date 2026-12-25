"""Envoi des courriels : Brevo en ligne, serveur SMTP local (Mailpit) en développement.

Appelé par les routes qui envoient un courriel, toujours en tâche de fond (BackgroundTasks) après la
réponse : inscription, mot de passe, MFA, invitation du personnel, vie privée. Les textes sont dans
email_texts.py.
"""

import logging
import smtplib
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
BREVO_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class Email:
    """Courriel prêt à partir : destinataire, sujet et texte brut."""

    to: str
    subject: str
    body: str


EmailSender = Callable[[Email], None]


def get_email_sender() -> EmailSender:
    """Dépendance FastAPI : la fonction d'envoi. Les tests la remplacent pour lire les courriels
    sans les envoyer.
    """
    return send_email


def send_email(email: Email) -> None:
    """Envoie un courriel. Un échec est journalisé sans l'adresse du destinataire."""
    settings = get_settings()
    try:
        if settings.brevo_api_key and settings.brevo_api_key.get_secret_value():
            send_with_brevo(email, settings.brevo_api_key.get_secret_value(), settings.email_from)
        elif settings.smtp_host:
            send_with_smtp(email, settings.smtp_host, settings.smtp_port, settings.email_from)
        else:
            logger.error("courriel non envoyé : aucun fournisseur configuré")
    except (httpx.HTTPError, smtplib.SMTPException, OSError):
        logger.exception("courriel non envoyé")


def send_with_brevo(email: Email, api_key: str, sender: str) -> None:
    """Envoie par l'API HTTP de Brevo, utilisée en ligne quand BREVO_API_KEY est configurée."""
    response = httpx.post(
        BREVO_URL,
        headers={"api-key": api_key},
        json={
            "sender": {"email": sender, "name": "Clinique Physio Mont-Royal"},
            "to": [{"email": email.to}],
            "subject": email.subject,
            "textContent": email.body,
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()


def send_with_smtp(email: Email, host: str, port: int, sender: str) -> None:
    """Envoie par SMTP, vers Mailpit en développement (http://localhost:8025)."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = email.to
    message["Subject"] = email.subject
    message.set_content(email.body)
    with smtplib.SMTP(host, port, timeout=TIMEOUT_SECONDS) as smtp:
        smtp.send_message(message)
