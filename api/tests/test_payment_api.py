"""Paiement du dépôt par carte dans la page (B-BKG-03, B-BKG-04, ADR 0012). Stripe est simulé."""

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
    IntentRequest,
    PaymentIntent,
    PaymentUnavailableError,
    StripeClient,
    get_payment_gateway,
)
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user

START = clinic_datetime(clinic_today() + timedelta(days=7), time(10))
PUBLIC_KEY = "pk_test_public"


def url(appointment) -> str:
    return f"/api/v1/appointments/{appointment.id}/pay"


class FakeStripe:
    """Remplace Stripe : garde les demandes ; `paid` simule la carte validée."""

    def __init__(self):
        self.created: list[IntentRequest] = []
        self.read: list[str] = []
        self.failing = False
        self.paid: set[str] = set()

    def create_intent(self, request: IntentRequest) -> PaymentIntent:
        if self.failing:
            raise PaymentUnavailableError
        self.created.append(request)
        number = len(self.created)
        return PaymentIntent(
            id=f"pi_test_{number}",
            status="requires_payment_method",
            client_secret=f"pi_test_{number}_secret_x",
        )

    def read_intent(self, intent_id: str) -> PaymentIntent:
        self.read.append(intent_id)
        if intent_id in self.paid:
            return PaymentIntent(
                id=intent_id, status="succeeded", amount_received=2500, currency="cad"
            )
        return PaymentIntent(
            id=intent_id, status="requires_payment_method", client_secret=f"{intent_id}_secret_x"
        )


@pytest.fixture
def stripe(api, monkeypatch):
    fake = FakeStripe()
    app.dependency_overrides[get_payment_gateway] = lambda: fake
    monkeypatch.setattr(
        "app.services.payments.get_settings",
        lambda: Settings(stripe_publishable_key=PUBLIC_KEY),
    )
    return fake


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session))


@pytest.fixture
def as_anne(anne, session, connect):
    return connect(session.get(User, anne.user_id))


@pytest.fixture
def appointment(session, anne):
    """Plage retenue par Anne il y a un instant : 10 minutes pour payer."""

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


def test_prepare_le_champ_carte_pour_les_10_minutes(api, session, stripe, appointment, as_anne):
    held = appointment()
    pay_until = held.hold_expires_at

    response = api.post(url(held), headers=as_anne)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pending_payment"
    assert body["client_secret"] == "pi_test_1_secret_x"
    assert body["publishable_key"] == PUBLIC_KEY
    # Le champ carte se ferme à la fin de la retenue : toujours 10 minutes en tout.
    assert datetime.fromisoformat(body["pay_until"]) == pay_until
    session.refresh(held)
    assert held.status == "pending_payment"
    # Deux minutes de plus seulement, pour une carte validée à la dernière seconde.
    assert held.hold_expires_at == pay_until + timedelta(minutes=2)

    [payment] = payments_of(session, held)
    assert (payment.status, payment.type, payment.method) == ("pending", "deposit", "stripe")
    assert payment.amount_cents == 2500
    assert payment.stripe_id == payment.stripe_payment_intent == "pi_test_1"

    [sent] = stripe.created
    assert sent.amount_cents == 2500
    assert sent.description == "Dépôt · Suivi"
    assert sent.metadata == {"appointment_id": str(held.id), "payment_id": str(payment.id)}
    assert sent.idempotency_key == f"deposit-{payment.id}"

    history = session.scalars(
        select(AppointmentStatusHistory.to_status).where(
            AppointmentStatusHistory.appointment_id == held.id
        )
    ).all()
    assert "pending_payment" in history
    assert session.scalar(select(AuditLog).where(AuditLog.action == "payment.start"))


def test_redemander_rend_le_meme_paiement(api, session, stripe, appointment, as_anne):
    held = appointment()
    first = api.post(url(held), headers=as_anne).json()

    again = api.post(url(held), headers=as_anne)

    assert again.status_code == 200
    assert again.json() == first
    assert len(stripe.created) == 1
    assert stripe.read == ["pi_test_1"]
    assert len(payments_of(session, held)) == 1


def test_carte_validee_le_rendez_vous_est_confirme(api, session, stripe, appointment, as_anne):
    held = appointment()
    api.post(url(held), headers=as_anne)
    stripe.paid.add("pi_test_1")

    # Le site redemande après la carte : l'API relit le paiement chez Stripe.
    response = api.post(url(held), headers=as_anne)

    assert response.json() == {
        "status": "confirmed",
        "client_secret": None,
        "publishable_key": None,
        "pay_until": None,
    }
    session.refresh(held)
    assert held.status == "confirmed"
    [payment] = payments_of(session, held)
    assert payment.status == "succeeded"
    # Confirmé par le système, sur la foi de Stripe, pas du navigateur.
    confirmed = session.scalars(
        select(AppointmentStatusHistory).where(
            AppointmentStatusHistory.appointment_id == held.id,
            AppointmentStatusHistory.to_status == "confirmed",
        )
    ).one()
    assert confirmed.actor_id is None
    # Redemander ne change plus rien.
    assert api.post(url(held), headers=as_anne).json()["status"] == "confirmed"


def test_la_carte_n_est_plus_proposee_apres_10_minutes(api, session, stripe, appointment, as_anne):
    held = appointment()
    api.post(url(held), headers=as_anne)
    # Fin des 10 minutes : seul le court délai de confirmation reste.
    held.hold_expires_at = datetime.now(UTC) + timedelta(minutes=1)
    session.flush()

    response = api.post(url(held), headers=as_anne)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "hold_expired"


def test_une_carte_validee_a_la_derniere_seconde_confirme(
    api, session, stripe, appointment, as_anne
):
    held = appointment()
    api.post(url(held), headers=as_anne)
    held.hold_expires_at = datetime.now(UTC) + timedelta(minutes=1)
    session.flush()
    stripe.paid.add("pi_test_1")

    assert api.post(url(held), headers=as_anne).json()["status"] == "confirmed"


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


def test_un_rendez_vous_annule_ne_se_paie_pas(api, stripe, appointment, as_anne):
    response = api.post(url(appointment(status="cancelled_by_patient")), headers=as_anne)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "not_payable"
    assert stripe.created == []


def test_sans_depot_le_rendez_vous_est_confirme(api, session, stripe, appointment, as_anne):
    held = appointment(deposit_cents=0)

    response = api.post(url(held), headers=as_anne)

    assert response.json()["status"] == "confirmed"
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


def test_sans_cle_stripe_le_paiement_est_indisponible(
    api, appointment, as_anne, monkeypatch, caplog
):
    monkeypatch.setattr(
        "app.services.stripe_client.get_settings", lambda: Settings(stripe_secret_key=None)
    )

    response = api.post(url(appointment()), headers=as_anne)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "payment_unavailable"
    # Le journal de l'hébergeur dit quelle variable manque.
    assert "STRIPE_SECRET_KEY absente" in caplog.text


def test_sans_cle_publique_le_paiement_est_indisponible(
    api, session, stripe, appointment, as_anne, monkeypatch, caplog
):
    monkeypatch.setattr(
        "app.services.payments.get_settings", lambda: Settings(stripe_publishable_key=None)
    )
    held = appointment()

    assert api.post(url(held), headers=as_anne).status_code == 503
    assert stripe.created == []
    assert "STRIPE_PUBLISHABLE_KEY absente" in caplog.text
    session.refresh(held)
    assert held.status == "held"


def test_un_paiement_abandonne_libere_la_plage(session, appointment):
    abandoned = appointment(status="pending_payment")
    abandoned.hold_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()

    assert expire_stale_holds(session, datetime.now(UTC)) == 1
    session.refresh(abandoned)
    assert abandoned.status == "expired"


@pytest.mark.parametrize("key", ["pk_live_abc", "sk_test_abc", "public"])
def test_seule_une_cle_publique_de_test_est_acceptee(key):
    with pytest.raises(ValidationError, match="clé de test"):
        Settings(stripe_publishable_key=key)


@pytest.mark.parametrize("key", ["sk_live_abc", "pk_test_abc", "secret"])
def test_seule_une_cle_de_test_est_acceptee(key):
    with pytest.raises(ValidationError, match="clé de test"):
        Settings(stripe_secret_key=key)


def test_le_client_cree_un_paiement_par_carte(monkeypatch):
    calls = []

    def fake_request(method, address, **options):
        calls.append((method, address, options))
        body = {
            "id": "pi_test_9",
            "status": "requires_payment_method",
            "client_secret": "pi_test_9_secret_y",
            "amount_received": 0,
            "currency": "cad",
        }
        return httpx.Response(200, json=body, request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", fake_request)
    client = StripeClient("sk_test_secret", "https://api.stripe.test/")

    intent = client.create_intent(
        IntentRequest(
            amount_cents=2500,
            description="Dépôt · Suivi",
            metadata={"appointment_id": "a1"},
            idempotency_key="deposit-p1",
        )
    )

    assert intent == PaymentIntent(
        "pi_test_9", "requires_payment_method", "pi_test_9_secret_y", 0, "cad"
    )
    [(method, address, options)] = calls
    assert (method, address) == ("POST", "https://api.stripe.test/v1/payment_intents")
    assert options["auth"] == ("sk_test_secret", "")
    assert options["headers"] == {"Idempotency-Key": "deposit-p1"}
    assert options["data"] == {
        "amount": "2500",
        "currency": "cad",
        "automatic_payment_methods[enabled]": "true",
        "automatic_payment_methods[allow_redirects]": "never",
        "description": "Dépôt · Suivi",
        "metadata[appointment_id]": "a1",
    }


def test_une_erreur_de_stripe_devient_503(monkeypatch, caplog):
    def refused(method, address, **options):
        body = {"error": {"message": "carte du patient"}}
        return httpx.Response(401, json=body, request=httpx.Request(method, address))

    monkeypatch.setattr(httpx, "request", refused)

    with pytest.raises(PaymentUnavailableError):
        StripeClient("sk_test_secret", "https://api.stripe.test").read_intent("pi_test_1")
    # Le code de Stripe est noté, jamais sa réponse ni la clé.
    assert "Stripe a répondu 401 (HTTPStatusError)" in caplog.text
    assert "carte du patient" not in caplog.text
    assert "sk_test_secret" not in caplog.text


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
        StripeClient("sk_test_secret", "https://api.stripe.test").read_intent("pi_test_1")
