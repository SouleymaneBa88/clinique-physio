import logging
import smtplib

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.services import email as email_service
from app.services.email import Email, send_email

MESSAGE = Email(to="patient@example.com", subject="Essai", body="Bonjour")


@pytest.fixture
def configure(monkeypatch):
    def apply(**values):
        settings = Settings(**values)
        monkeypatch.setattr(email_service, "get_settings", lambda: settings)

    return apply


def test_brevo_receives_the_message(configure, monkeypatch):
    configure(brevo_api_key=SecretStr("cle-de-test"), email_from="clinique@example.com")
    calls = []

    def fake_post(url, **options):
        calls.append(options)
        return httpx.Response(201, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    send_email(MESSAGE)

    assert calls[0]["headers"] == {"api-key": "cle-de-test"}
    assert calls[0]["json"]["to"] == [{"email": "patient@example.com"}]


def test_smtp_receives_the_message(configure, monkeypatch):
    configure(smtp_host="127.0.0.1")
    sent = []
    monkeypatch.setattr(smtplib.SMTP, "__init__", lambda self, *a, **k: None)
    monkeypatch.setattr(smtplib.SMTP, "__exit__", lambda self, *a: None)
    monkeypatch.setattr(smtplib.SMTP, "send_message", lambda self, m: sent.append(m))
    send_email(MESSAGE)

    assert sent[0]["To"] == "patient@example.com"


@pytest.mark.parametrize("values", [{}, {"smtp_host": "127.0.0.1", "smtp_port": 1}])
def test_failure_is_logged_without_the_address(configure, caplog, values):
    configure(**values)
    with caplog.at_level(logging.ERROR):
        send_email(MESSAGE)

    assert "courriel non envoyé" in caplog.text
    assert "patient@example.com" not in caplog.text
