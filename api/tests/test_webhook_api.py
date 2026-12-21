"""Webhook Stripe signé et idempotent (L2-04, B-BKG-04, ADR 0012). Stripe est simulé."""

import json
import time
from datetime import UTC, datetime, timedelta
from datetime import time as clock

import pytest
from sqlalchemy import func, select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.config import Settings
from app.core.stripe_signature import InvalidSignatureError, sign, verify_signature
from app.main import app
from app.models import AppointmentStatusHistory, Payment, PaymentEvent
from app.services.stripe_client import PaymentUnavailableError, Refund, get_gateway_factory
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

URL = "/api/v1/payments/webhook"
SECRET = "whsec_test_secret"
START = clinic_datetime(clinic_today() + timedelta(days=7), clock(10))


class FakeStripe:
    def __init__(self):
        self.refunds: list[tuple[str, int, str]] = []
        self.failing = False

    def refund(self, payment_intent: str, amount_cents: int, idempotency_key: str) -> Refund:
        if self.failing:
            raise PaymentUnavailableError
        self.refunds.append((payment_intent, amount_cents, idempotency_key))
        return Refund(id=f"re_test_{len(self.refunds)}", status="succeeded")


@pytest.fixture
def stripe(api, monkeypatch):
    fake = FakeStripe()
    app.dependency_overrides[get_gateway_factory] = lambda: lambda: fake
    monkeypatch.setattr(
        "app.routers.payments.get_settings", lambda: Settings(stripe_webhook_secret=SECRET)
    )
    return fake


@pytest.fixture
def pending(session):
    """Rendez-vous en attente de paiement, avec son paiement Stripe pi_test_1."""
    anne = add_patient(session, add_user(session))
    appointment = add_appointment(
        session,
        patient=anne,
        therapist=add_therapist(session),
        service=add_service(session, deposit_cents=2500),
        start=START,
        status="pending_payment",
        hold_expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    payment = add(
        session,
        Payment(
            appointment_id=appointment.id,
            amount_cents=2500,
            type="deposit",
            method="stripe",
            status="pending",
            stripe_id="pi_test_1",
            stripe_payment_intent="pi_test_1",
        ),
    )
    return appointment, payment


def event(kind="payment_intent.succeeded", event_id="evt_1", **intent):
    body = {
        "id": "pi_test_1",
        "object": "payment_intent",
        "status": "succeeded",
        "amount_received": 2500,
        "currency": "cad",
    }
    return {"id": event_id, "type": kind, "data": {"object": body | intent}}


def send(api, body, secret=SECRET, timestamp=None, header=None):
    payload = json.dumps(body).encode()
    signature = header or sign(payload, secret, timestamp or int(time.time()))
    return api.post(
        URL, content=payload, headers={"Stripe-Signature": signature, "Content-Type": "json"}
    )


def statuses(session, appointment):
    return session.scalars(
        select(AppointmentStatusHistory.to_status)
        .where(AppointmentStatusHistory.appointment_id == appointment.id)
        .order_by(AppointmentStatusHistory.created_at)
    ).all()


def test_un_depot_paye_confirme_le_rendez_vous(api, session, stripe, pending):
    appointment, payment = pending

    response = send(api, event())

    assert response.status_code == 204
    session.refresh(appointment)
    session.refresh(payment)
    assert appointment.status == "confirmed"
    assert payment.status == "succeeded"
    # Noté pour un remboursement éventuel (annulation 24 h avant, B-BKG-06).
    assert payment.stripe_payment_intent == "pi_test_1"
    [recorded] = session.scalars(select(PaymentEvent)).all()
    assert (recorded.stripe_event_id, recorded.payment_id) == ("evt_1", payment.id)
    assert recorded.processed_at is not None
    # Confirmé par le système, sans auteur humain.
    last = session.scalars(
        select(AppointmentStatusHistory).where(
            AppointmentStatusHistory.appointment_id == appointment.id,
            AppointmentStatusHistory.to_status == "confirmed",
        )
    ).one()
    assert last.actor_id is None


def test_le_meme_evenement_recu_deux_fois_est_traite_une_fois(api, session, stripe, pending):
    appointment, _ = pending

    assert send(api, event()).status_code == 204
    assert send(api, event()).status_code == 204

    assert session.scalar(select(func.count()).select_from(PaymentEvent)) == 1
    assert statuses(session, appointment).count("confirmed") == 1


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "t=abc,v1=00",
        "v1=00",
        "t=1700000000",
    ],
)
def test_une_signature_absente_ou_illisible_est_refusee(api, session, stripe, pending, header):
    payload = json.dumps(event()).encode()
    headers = {} if header is None else {"Stripe-Signature": header}

    response = api.post(URL, content=payload, headers=headers)

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_signature"
    session.refresh(pending[0])
    assert pending[0].status == "pending_payment"


def test_une_signature_fausse_est_refusee(api, session, stripe, pending):
    response = send(api, event(), secret="whsec_autre")

    assert response.status_code == 400
    session.refresh(pending[0])
    assert pending[0].status == "pending_payment"
    assert session.scalar(select(func.count()).select_from(PaymentEvent)) == 0


def test_un_corps_modifie_apres_signature_est_refuse(api, stripe, pending):
    signed = json.dumps(event(amount_received=1)).encode()
    header = sign(signed, SECRET, int(time.time()))

    response = api.post(
        URL, content=json.dumps(event()).encode(), headers={"Stripe-Signature": header}
    )

    assert response.status_code == 400


def test_un_vieil_evenement_rejoue_est_refuse(api, stripe, pending):
    response = send(api, event(), timestamp=int(time.time()) - 600)

    assert response.status_code == 400


def test_sans_secret_le_webhook_est_indisponible(api, monkeypatch, pending):
    monkeypatch.setattr(
        "app.routers.payments.get_settings", lambda: Settings(stripe_webhook_secret=None)
    )

    assert send(api, event()).status_code == 503


def test_un_paiement_annule_libere_la_plage(api, session, stripe, pending):
    appointment, payment = pending

    send(api, event("payment_intent.canceled", status="canceled", amount_received=0))

    session.refresh(appointment)
    session.refresh(payment)
    assert (appointment.status, payment.status) == ("expired", "failed")


def test_un_paiement_arrive_trop_tard_est_rembourse(api, session, stripe, pending):
    appointment, payment = pending
    appointment.hold_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    appointment.status = "expired"
    session.flush()

    assert send(api, event()).status_code == 204

    session.refresh(appointment)
    assert appointment.status == "expired"
    assert stripe.refunds == [("pi_test_1", 2500, f"refund-{payment.id}")]
    refund = session.scalar(select(Payment).where(Payment.type == "refund"))
    assert (refund.amount_cents, refund.status, refund.stripe_id) == (
        2500,
        "succeeded",
        "re_test_1",
    )


def test_un_remboursement_impossible_sera_retente(api, session, stripe, pending):
    appointment, _ = pending
    appointment.status = "expired"
    session.flush()
    stripe.failing = True

    assert send(api, event()).status_code == 503
    # Rien n'est noté : Stripe renverra l'événement et le remboursement sera retenté.
    assert session.scalar(select(func.count()).select_from(PaymentEvent)) == 0

    stripe.failing = False
    assert send(api, event()).status_code == 204
    assert len(stripe.refunds) == 1


def test_un_montant_inattendu_ne_confirme_rien(api, session, stripe, pending):
    send(api, event(amount_received=100))

    session.refresh(pending[0])
    assert pending[0].status == "pending_payment"


def test_un_evenement_sans_rapport_est_note_et_ignore(api, session, stripe, pending):
    assert send(api, event("customer.created", event_id="evt_2")).status_code == 204
    assert send(api, event(id="pi_test_inconnu", event_id="evt_3")).status_code == 204

    session.refresh(pending[0])
    assert pending[0].status == "pending_payment"
    assert session.scalar(select(func.count()).select_from(PaymentEvent)) == 2


def test_un_evenement_illisible_est_refuse(api, stripe):
    payload = b"pas du json"
    response = api.post(
        URL, content=payload, headers={"Stripe-Signature": sign(payload, SECRET, int(time.time()))}
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_event"


def test_une_seule_bonne_signature_parmi_plusieurs_suffit():
    payload = b"{}"
    now = int(time.time())
    good = sign(payload, SECRET, now).split("v1=")[1]

    verify_signature(payload, f"t={now},v1={'0' * 64},v1={good}", SECRET)
    with pytest.raises(InvalidSignatureError):
        verify_signature(payload, f"t={now},v1={'0' * 64}", SECRET)


def test_une_carte_refusee_laisse_le_patient_reessayer(api, session, stripe, pending):
    appointment, payment = pending

    failed = event("payment_intent.payment_failed", status="requires_payment_method")
    assert send(api, failed).status_code == 204

    session.refresh(appointment)
    session.refresh(payment)
    assert (appointment.status, payment.status) == ("pending_payment", "pending")
