"""Paiement du dépôt avec Stripe Checkout (B-BKG-04, ADR 0011). Stripe est simulé."""

from datetime import UTC, datetime, time, timedelta

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.config import Settings
from app.main import app
from app.models import AppointmentStatusHistory, AuditLog, Payment, User
from app.services.booking import expire_stale_holds
from app.services.stripe_client import (
    CheckoutRequest,
    CheckoutSession,
    PaymentUnavailableError,
    StripeClient,
    get_payment_gateway,
)
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user

START = clinic_datetime(clinic_today() + timedelta(days=7), time(10))


def url(appointment) -> str:
    return f"/api/v1/appointments/{appointment.id}/checkout"


class FakeStripe:
    """Remplace Stripe : garde les demandes, renvoie une session ouverte."""

    def __init__(self):
        self.created: list[CheckoutRequest] = []
        self.read: list[str] = []
        self.failing = False

    def create_checkout(self, request: CheckoutRequest) -> CheckoutSession:
        if self.failing:
            raise PaymentUnavailableError
        self.created.append(request)
        number = len(self.created)
        return CheckoutSession(
            id=f"cs_test_{number}", url=f"https://checkout.stripe.test/{number}", status="open"
        )

    def read_checkout(self, session_id: str) -> CheckoutSession:
        self.read.append(session_id)
        return CheckoutSession(
            id=session_id, url=f"https://checkout.stripe.test/{session_id[-1]}", status="open"
        )


@pytest.fixture
def stripe(api):
    fake = FakeStripe()
    app.dependency_overrides[get_payment_gateway] = lambda: fake
    return fake


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session))


@pytest.fixture
def as_anne(anne, session, connect):
    return connect(session.get(User, anne.user_id))


@pytest.fixture
def appointment(session, anne):
    """Plage retenue par Anne il y a un instant."""

    def create(status="held", deposit_cents=2500, **fields):
        service = add_service(session, deposit_cents=deposit_cents)
        return add_appointment(
            session,
            patient=anne,
            therapist=add_therapist(session),
            service=service,
            start=START,
            status=status,
            **fields,
        )

    return create


def payments_of(session, appointment) -> list[Payment]:
    return list(session.scalars(select(Payment).where(Payment.appointment_id == appointment.id)))


def test_ouvre_la_page_de_paiement_et_attend_le_depot(api, session, stripe, appointment, as_anne):
    held = appointment()
    before = datetime.now(UTC)

    response = api.post(url(held), headers=as_anne)

    assert response.status_code == 200
    assert response.json() == {
        "status": "pending_payment",
        "checkout_url": "https://checkout.stripe.test/1",
    }
    session.refresh(held)
    assert held.status == "pending_payment"
    # 30 minutes chez Stripe, plus 5 minutes pour un webhook en retard.
    assert before + timedelta(minutes=34) < held.hold_expires_at < before + timedelta(minutes=36)

    [payment] = payments_of(session, held)
    assert (payment.status, payment.type, payment.method) == ("pending", "deposit", "stripe")
    assert payment.amount_cents == 2500
    assert payment.stripe_id == "cs_test_1"

    [sent] = stripe.created
    assert sent.amount_cents == 2500
    assert sent.product_name == "Dépôt · Suivi"
    assert sent.language == "fr"
    assert sent.metadata == {"appointment_id": str(held.id), "payment_id": str(payment.id)}
    assert sent.idempotency_key == f"deposit-{payment.id}"
    assert sent.success_url.endswith("/compte?paiement=recu")
    assert sent.cancel_url.endswith("/compte?paiement=annule")

    history = session.scalars(
        select(AppointmentStatusHistory.to_status).where(
            AppointmentStatusHistory.appointment_id == held.id
        )
    ).all()
    assert "pending_payment" in history
    assert session.scalar(select(AuditLog).where(AuditLog.action == "payment.checkout"))


def test_redemander_rouvre_la_meme_page(api, session, stripe, appointment, as_anne):
    held = appointment()
    first = api.post(url(held), headers=as_anne).json()

    again = api.post(url(held), headers=as_anne)

    assert again.status_code == 200
    assert again.json() == first
    assert len(stripe.created) == 1
    assert stripe.read == ["cs_test_1"]
    assert len(payments_of(session, held)) == 1


def test_le_rendez_vous_d_un_autre_patient_est_introuvable(
    api, session, stripe, appointment, connect
):
    held = appointment()
    other = add_patient(session, add_user(session, "bob@example.com"))

    response = api.post(url(held), headers=connect(session.get(User, other.user_id)))

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "appointment_not_found"
    assert stripe.created == []


def test_seul_un_patient_paie(api, session, stripe, appointment, connect):
    held = appointment()
    therapist = session.get(User, add_therapist(session, "lea").user_id)

    assert api.post(url(held), headers=connect(therapist)).status_code == 403
    assert api.post(url(held)).status_code == 401
    assert stripe.created == []


def test_une_retenue_depassee_ne_se_paie_plus(api, stripe, appointment, as_anne):
    late = appointment(hold_expires_at=datetime.now(UTC) - timedelta(seconds=1))

    response = api.post(url(late), headers=as_anne)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "hold_expired"
    assert stripe.created == []


def test_un_rendez_vous_confirme_ne_se_paie_pas_deux_fois(api, stripe, appointment, as_anne):
    response = api.post(url(appointment(status="confirmed")), headers=as_anne)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "not_payable"
    assert stripe.created == []


def test_sans_depot_le_rendez_vous_est_confirme(api, session, stripe, appointment, as_anne):
    held = appointment(deposit_cents=0)

    response = api.post(url(held), headers=as_anne)

    assert response.json() == {"status": "confirmed", "checkout_url": None}
    session.refresh(held)
    assert held.status == "confirmed"
    assert stripe.created == []
    assert payments_of(session, held) == []


def test_stripe_injoignable_ne_change_rien(api, session, stripe, appointment, as_anne):
    held = appointment()
    stripe.failing = True

    response = api.post(url(held), headers=as_anne)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "payment_unavailable"
    session.refresh(held)
    assert held.status == "held"
    assert payments_of(session, held) == []


def test_sans_cle_stripe_le_paiement_est_indisponible(api, appointment, as_anne, monkeypatch):
    monkeypatch.setattr(
        "app.services.stripe_client.get_settings", lambda: Settings(stripe_secret_key=None)
    )

    response = api.post(url(appointment()), headers=as_anne)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "payment_unavailable"


def test_un_paiement_abandonne_libere_la_plage(session, appointment):
    abandoned = appointment(status="pending_payment")
    abandoned.hold_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()

    assert expire_stale_holds(session, datetime.now(UTC)) == 1
    session.refresh(abandoned)
    assert abandoned.status == "expired"


@pytest.mark.parametrize("key", ["sk_live_abc", "pk_test_abc", "secret"])
def test_seule_une_cle_de_test_est_acceptee(key):
    with pytest.raises(ValidationError, match="clé de test"):
        Settings(stripe_secret_key=key)


def test_le_client_envoie_un_formulaire_a_stripe(monkeypatch):
    calls = []

    def fake_request(method, address, **options):
        calls.append((method, address, options))
        body = {"id": "cs_test_9", "url": "https://checkout.stripe.com/c/9", "status": "open"}
        return httpx.Response(200, json=body, request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", fake_request)
    client = StripeClient("sk_test_secret", "https://api.stripe.test/")
    expires = datetime(2026, 12, 21, 15, 30, tzinfo=UTC)

    session = client.create_checkout(
        CheckoutRequest(
            amount_cents=2500,
            product_name="Dépôt · Suivi",
            language="fr",
            success_url="https://site/ok",
            cancel_url="https://site/annule",
            expires_at=expires,
            metadata={"appointment_id": "a1"},
            idempotency_key="deposit-p1",
        )
    )

    assert session == CheckoutSession("cs_test_9", "https://checkout.stripe.com/c/9", "open")
    [(method, address, options)] = calls
    assert (method, address) == ("POST", "https://api.stripe.test/v1/checkout/sessions")
    assert options["auth"] == ("sk_test_secret", "")
    assert options["headers"] == {"Idempotency-Key": "deposit-p1"}
    form = options["data"]
    assert form["mode"] == "payment"
    assert form["line_items[0][price_data][currency]"] == "cad"
    assert form["adaptive_pricing[enabled]"] == "false"
    assert form["line_items[0][price_data][unit_amount]"] == "2500"
    assert form["expires_at"] == str(int(expires.timestamp()))
    assert form["metadata[appointment_id]"] == "a1"
    assert form["payment_intent_data[metadata][appointment_id]"] == "a1"


def test_une_erreur_de_stripe_devient_503(monkeypatch):
    def refused(method, address, **options):
        return httpx.Response(402, json={"error": {}}, request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", refused)

    with pytest.raises(PaymentUnavailableError):
        StripeClient("sk_test_secret", "https://api.stripe.test").read_checkout("cs_test_1")


def test_le_client_demande_un_remboursement(monkeypatch):
    calls = []

    def fake_request(method, address, **options):
        calls.append((method, address, options))
        body = {"id": "re_test_1", "status": "succeeded"}
        return httpx.Response(200, json=body, request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", fake_request)

    refund = StripeClient("sk_test_secret", "https://api.stripe.test").refund(
        "pi_test_1", 2500, "refund-p1"
    )

    assert (refund.id, refund.status) == ("re_test_1", "succeeded")
    [(method, address, options)] = calls
    assert (method, address) == ("POST", "https://api.stripe.test/v1/refunds")
    assert options["data"] == {"payment_intent": "pi_test_1", "amount": "2500"}
    assert options["headers"] == {"Idempotency-Key": "refund-p1"}


def test_une_reponse_illisible_de_stripe_devient_503(monkeypatch):
    def odd(method, address, **options):
        return httpx.Response(200, json=["?"], request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", odd)

    with pytest.raises(PaymentUnavailableError):
        StripeClient("sk_test_secret", "https://api.stripe.test").read_checkout("cs_test_1")
