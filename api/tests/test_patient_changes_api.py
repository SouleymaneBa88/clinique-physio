"""Report et annulation par le patient, règle des 24 h, remboursement test (B-BKG-06, RA-B-03).

Stripe est simulé. Les 24 h sont une durée réelle : vérifiée aux deux changements d'heure.
"""

from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.clinic_time import clinic_datetime, clinic_today
from app.main import app
from app.models import (
    AppointmentStatusHistory,
    AuditLog,
    AvailabilityRule,
    Payment,
    TherapistService,
    User,
)
from app.services.payments import refund_due
from app.services.stripe_client import (
    PaymentUnavailableError,
    Refund,
    get_gateway_factory,
)
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/appointments"
DAY = clinic_today() + timedelta(days=7)


def at(hour, minute=0, day=DAY):
    return clinic_datetime(day, time(hour, minute))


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
def stripe(api):
    fake = FakeStripe()
    app.dependency_overrides[get_gateway_factory] = lambda: lambda: fake
    return fake


@pytest.fixture
def clinic(session):
    """Lea et Paul offrent le suivi (30 min) chaque jour de 9 h à 17 h."""

    class Clinic:
        follow_up = add_service(session, duration_min=30, deposit_cents=2500)
        lea = add_therapist(session, "lea")
        paul = add_therapist(session, "paul")

    for therapist in (Clinic.lea, Clinic.paul):
        add(session, TherapistService(therapist_id=therapist.id, service_id=Clinic.follow_up.id))
        for weekday in range(1, 8):
            add(
                session,
                AvailabilityRule(
                    therapist_id=therapist.id,
                    weekday=weekday,
                    start_time=time(9),
                    end_time=time(17),
                ),
            )
    return Clinic()


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session))


@pytest.fixture
def as_anne(anne, session, connect):
    return connect(session.get(User, anne.user_id))


@pytest.fixture
def booked(session, anne, clinic):
    """Rendez-vous confirmé d'Anne ; `paid` ajoute le dépôt payé en ligne."""

    def create(start, paid=True, intent="pi_test_1", evaluated=True):
        if evaluated:
            # Évaluation initiale déjà faite : un suivi peut se déplacer (RA-B-04).
            evaluation = add_service(session, duration_min=60, is_initial_evaluation=True)
            add_appointment(
                session,
                patient=anne,
                therapist=clinic.lea,
                service=evaluation,
                start=at(9, day=clinic_today() - timedelta(days=20)),
                status="completed",
            )
        appointment = add_appointment(
            session,
            patient=anne,
            therapist=clinic.lea,
            service=clinic.follow_up,
            start=start,
            hold_expires_at=start,
        )
        if paid:
            add(
                session,
                Payment(
                    appointment_id=appointment.id,
                    amount_cents=2500,
                    type="deposit",
                    method="stripe",
                    status="succeeded",
                    stripe_id=f"pi_test_{appointment.id}",
                    stripe_payment_intent=intent,
                ),
            )
        return appointment

    return create


def refusal(response):
    return response.status_code, response.json()["detail"]["code"]


def payments_of(session, appointment, kind):
    return list(
        session.scalars(
            select(Payment).where(Payment.appointment_id == appointment.id, Payment.type == kind)
        )
    )


def actions(session):
    return [line.action for line in session.scalars(select(AuditLog).order_by(AuditLog.id))]


# La règle des 24 h : une durée réelle, y compris aux changements d'heure (B-D2).


def test_refund_at_exactly_24_hours_and_not_one_second_later():
    start = at(10)
    assert refund_due(start, start - timedelta(hours=24))
    assert not refund_due(start, start - timedelta(hours=24) + timedelta(seconds=1))


def test_24_hours_across_the_fall_change_are_25_on_the_clock():
    # Dimanche 1er novembre 2026 : on recule d'une heure. 10 h dimanche = 11 h samedi + 24 h.
    start = clinic_datetime(date(2026, 11, 1), time(10))
    assert refund_due(start, clinic_datetime(date(2026, 10, 31), time(10, 30)))
    assert refund_due(start, clinic_datetime(date(2026, 10, 31), time(11)))
    assert not refund_due(start, clinic_datetime(date(2026, 10, 31), time(11, 1)))


def test_24_hours_across_the_spring_change_are_23_on_the_clock():
    # Dimanche 8 mars 2026 : on avance d'une heure. 10 h dimanche = 9 h samedi + 24 h.
    start = clinic_datetime(date(2026, 3, 8), time(10))
    assert refund_due(start, clinic_datetime(date(2026, 3, 7), time(9)))
    assert not refund_due(start, clinic_datetime(date(2026, 3, 7), time(9, 30)))


# Annulation.


def test_cancelling_24_hours_ahead_refunds_the_deposit(api, session, stripe, anne, booked, as_anne):
    appointment = booked(at(10))

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert response.status_code == 200
    assert response.json() == {
        "status": "cancelled_by_patient",
        "deposit": "refunded",
        "refund_cents": 2500,
    }
    [deposit] = payments_of(session, appointment, "deposit")
    assert stripe.refunds == [("pi_test_1", 2500, f"refund-{deposit.id}")]
    [refund] = payments_of(session, appointment, "refund")
    assert (refund.amount_cents, refund.status, refund.stripe_id) == (
        2500,
        "succeeded",
        "re_test_1",
    )
    session.refresh(appointment)
    assert appointment.status == "cancelled_by_patient"
    change = session.scalar(
        select(AppointmentStatusHistory).where(
            AppointmentStatusHistory.appointment_id == appointment.id,
            AppointmentStatusHistory.to_status == "cancelled_by_patient",
        )
    )
    assert change.actor_id == anne.user_id
    assert "appointment.cancel" in actions(session)


def test_cancelling_within_24_hours_keeps_the_deposit(api, session, stripe, booked, as_anne):
    appointment = booked(datetime.now(UTC) + timedelta(hours=23))

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert response.json() == {
        "status": "cancelled_by_patient",
        "deposit": "kept",
        "refund_cents": 0,
    }
    assert stripe.refunds == []
    assert payments_of(session, appointment, "refund") == []


def test_cancelling_without_an_online_deposit(api, stripe, booked, as_anne):
    # Réservé par l'accueil : le dépôt se paie à l'arrivée, rien à rendre.
    appointment = booked(at(10), paid=False)

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert response.json()["deposit"] == "none"
    assert stripe.refunds == []


def test_cancelling_twice_refunds_once(api, stripe, booked, as_anne):
    appointment = booked(at(10))
    api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    again = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert refusal(again) == (409, "not_changeable")
    assert len(stripe.refunds) == 1


def test_stripe_down_cancels_nothing(api, session, stripe, booked, as_anne):
    stripe.failing = True
    appointment = booked(at(10))

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert refusal(response) == (503, "payment_unavailable")
    session.refresh(appointment)
    assert appointment.status == "confirmed"
    assert payments_of(session, appointment, "refund") == []


def test_deposit_is_refunded_through_its_own_stripe_payment(api, stripe, booked, as_anne):
    # Le paiement Stripe du dépôt porte aussi son identifiant : il suffit pour rembourser.
    appointment = booked(at(10), intent=None)

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert response.json()["deposit"] == "refunded"
    assert stripe.refunds[0][0] == f"pi_test_{appointment.id}"


def test_another_patients_appointment_is_not_found(api, session, stripe, clinic, booked, connect):
    appointment = booked(at(10))
    bob = add_user(session, "bob@example.com")
    add_patient(session, bob)

    response = api.post(f"{API}/{appointment.id}/cancel", headers=connect(bob))

    assert refusal(response) == (404, "appointment_not_found")
    session.refresh(appointment)
    assert appointment.status == "confirmed"
    assert "appointment.change_denied" in actions(session)


def test_started_appointment_cannot_be_cancelled_online(api, stripe, booked, as_anne):
    appointment = booked(datetime.now(UTC) - timedelta(minutes=5))

    response = api.post(f"{API}/{appointment.id}/cancel", headers=as_anne)

    assert refusal(response) == (409, "not_changeable")


def test_staff_cannot_use_the_patient_route(api, session, stripe, booked, connect):
    appointment = booked(at(10))
    desk = connect(add_user(session, "accueil@example.com", "receptionist"))

    response = api.post(f"{API}/{appointment.id}/cancel", headers=desk)

    assert response.status_code == 403


def test_a_second_refund_row_is_refused_by_postgresql(session, booked):
    appointment = booked(at(10))
    refund = {"appointment_id": appointment.id, "amount_cents": 2500, "type": "refund"}
    add(session, Payment(**refund, method="stripe", status="succeeded", stripe_id="re_1"))

    with pytest.raises(IntegrityError):
        add(session, Payment(**refund, method="stripe", status="pending", stripe_id="re_2"))


# Lecture : ce que le portail affiche avant de décider.


def test_appointment_tells_until_when_changes_are_free(api, booked, as_anne):
    appointment = booked(at(10))

    body = api.get(f"/api/v1/me/appointments/{appointment.id}", headers=as_anne).json()

    assert body["deposit_paid_cents"] == 2500
    assert body["can_change"] is True
    assert datetime.fromisoformat(body["free_change_until"]) == at(10) - timedelta(hours=24)


# Report.


def test_reschedules_24_hours_ahead_and_keeps_the_deposit(
    api, session, stripe, clinic, booked, as_anne
):
    appointment = booked(at(10))

    response = api.post(
        f"{API}/{appointment.id}/reschedule",
        json={"start": at(14).isoformat(), "therapist_id": str(clinic.paul.id)},
        headers=as_anne,
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["status"]) == (str(appointment.id), "confirmed")
    assert datetime.fromisoformat(body["start"]) == at(14)
    assert body["therapist_name"] == "Paul Fictif"
    assert body["deposit_paid_cents"] == 2500
    assert stripe.refunds == []
    assert "appointment.reschedule" in actions(session)


def test_rescheduling_within_24_hours_is_refused(api, session, booked, as_anne):
    start = datetime.now(UTC) + timedelta(hours=20)
    appointment = booked(start)

    response = api.post(
        f"{API}/{appointment.id}/reschedule",
        json={"start": at(14).isoformat()},
        headers=as_anne,
    )

    assert refusal(response) == (409, "too_late_to_reschedule")
    session.refresh(appointment)
    assert appointment.during.lower == start


def test_new_slot_needs_48_hours_notice(api, session, booked, as_anne):
    # Le rendez-vous est dans 7 jours ; la nouvelle plage serait demain : trop tôt en ligne.
    appointment = booked(at(10))
    tomorrow = at(14, day=clinic_today() + timedelta(days=1))

    response = api.post(
        f"{API}/{appointment.id}/reschedule",
        json={"start": tomorrow.isoformat()},
        headers=as_anne,
    )

    assert refusal(response) == (422, "too_soon")
    session.refresh(appointment)
    assert appointment.during.lower == at(10)


def test_rescheduling_to_a_taken_slot_changes_nothing(api, session, clinic, booked, as_anne):
    appointment = booked(at(10))
    bob = add_patient(session, add_user(session, "bob@example.com"))
    add_appointment(
        session, patient=bob, therapist=clinic.lea, service=clinic.follow_up, start=at(14)
    )

    response = api.post(
        f"{API}/{appointment.id}/reschedule",
        json={"start": at(14).isoformat()},
        headers=as_anne,
    )

    assert refusal(response) == (409, "slot_unavailable")
    session.refresh(appointment)
    assert appointment.during.lower == at(10)


def test_rescheduling_too_far_ahead_is_refused(api, booked, as_anne):
    appointment = booked(at(10))
    far = at(10, day=clinic_today() + timedelta(days=61))

    response = api.post(
        f"{API}/{appointment.id}/reschedule", json={"start": far.isoformat()}, headers=as_anne
    )

    assert refusal(response) == (422, "too_far_ahead")


# Accueil : la même règle pour le dépôt.


@pytest.fixture
def desk(session, connect):
    return connect(add_user(session, "accueil@example.com", "receptionist"))


@pytest.mark.parametrize(
    ("requested_by", "deposit"),
    [("patient", "kept"), ("clinic", "refunded")],
)
def test_desk_cancel_within_24_hours(api, session, stripe, booked, desk, requested_by, deposit):
    appointment = booked(datetime.now(UTC) + timedelta(hours=3))

    response = api.post(
        f"/api/v1/desk/appointments/{appointment.id}/cancel",
        json={"requested_by": requested_by},
        headers=desk,
    )

    assert response.status_code == 200
    refunds = payments_of(session, appointment, "refund")
    assert len(refunds) == (1 if deposit == "refunded" else 0)
    assert len(stripe.refunds) == len(refunds)


def test_desk_cancel_for_the_patient_a_day_ahead_refunds(api, session, stripe, booked, desk):
    appointment = booked(at(10))

    api.post(
        f"/api/v1/desk/appointments/{appointment.id}/cancel",
        json={"requested_by": "patient"},
        headers=desk,
    )

    assert len(payments_of(session, appointment, "refund")) == 1
