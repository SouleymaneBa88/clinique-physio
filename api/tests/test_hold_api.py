"""Retenue d'une plage par le patient (B-BKG-01, B-BKG-03, RA-B-04, RA-B-05)."""

import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    AuditLog,
    AvailabilityRule,
    TherapistService,
    User,
)
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

URL = "/api/v1/appointments/hold"
DAY = clinic_today() + timedelta(days=7)


def at(hour, minute=0, day=DAY):
    return clinic_datetime(day, time(hour, minute))


@pytest.fixture
def clinic(session):
    """Paul et Lea offrent l'évaluation (60 min) et le suivi (30 min), chaque jour de 9 h à 17 h."""

    class Clinic:
        evaluation = add_service(session, duration_min=60, is_initial_evaluation=True)
        follow_up = add_service(session, duration_min=30)
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")

    for therapist in (Clinic.paul, Clinic.lea):
        for service in (Clinic.evaluation, Clinic.follow_up):
            add(session, TherapistService(therapist_id=therapist.id, service_id=service.id))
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
def ask(api, clinic, as_anne):
    def send(start, service=None, therapist=None, headers=None, **extra):
        body = {"service_id": str((service or clinic.evaluation).id), "start": start.isoformat()}
        if therapist:
            body["therapist_id"] = str(therapist.id)
        return api.post(URL, json=body | extra, headers=headers or as_anne)

    return send


@pytest.fixture
def existing(session, anne, clinic):
    """Rendez-vous déjà au dossier d'Anne."""

    def create(start, service=None, status="confirmed", therapist=None, hold_expires_at=None):
        return add_appointment(
            session,
            patient=anne,
            therapist=therapist or clinic.lea,
            service=service or clinic.follow_up,
            start=start,
            status=status,
            hold_expires_at=hold_expires_at,
        )

    return create


def refusal(response):
    return response.status_code, response.json()["detail"]["code"]


def test_patient_holds_a_free_slot_for_ten_minutes(ask, clinic, anne, session):
    before = datetime.now(UTC)
    response = ask(at(10), therapist=clinic.paul)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "held"
    assert (body["start"], body["end"]) == (at(10).isoformat(), at(11).isoformat())
    assert body["therapist_id"] == str(clinic.paul.id)
    assert body["deposit_cents"] == clinic.evaluation.deposit_cents
    expires = datetime.fromisoformat(body["hold_expires_at"])
    assert before + timedelta(minutes=10) <= expires <= datetime.now(UTC) + timedelta(minutes=10)

    appointment = session.get(Appointment, uuid.UUID(body["id"]))
    assert appointment.patient_id == anne.id
    history = session.scalars(select(AppointmentStatusHistory)).one()
    assert (history.to_status, history.actor_id) == ("held", anne.user_id)
    audit = session.scalars(select(AuditLog)).one()
    assert (audit.action, audit.patient_id, audit.resource_id) == (
        "appointment.hold",
        anne.id,
        body["id"],
    )


def test_without_therapist_the_first_free_one_is_chosen(ask, clinic, session, connect):
    taken = ask(at(10), therapist=clinic.paul).json()["therapist_id"]
    bob = add_user(session, "bob@example.com")
    add_patient(session, bob)

    response = ask(at(10), headers=connect(bob))

    assert response.status_code == 201
    assert {taken, response.json()["therapist_id"]} == {str(clinic.paul.id), str(clinic.lea.id)}


@pytest.mark.parametrize(
    "start",
    [
        pytest.param(at(10, 5), id="hors de la grille de 15 min"),
        pytest.param(at(8), id="avant l'ouverture"),
        pytest.param(at(16, 30), id="finirait après la fermeture"),
    ],
)
def test_only_a_real_free_slot_can_be_held(ask, clinic, start):
    assert refusal(ask(start, therapist=clinic.paul)) == (409, "slot_unavailable")


@pytest.mark.parametrize(
    "start",
    [
        pytest.param(datetime.now(UTC).replace(microsecond=0) - timedelta(days=1), id="passé"),
        pytest.param(at(10, day=clinic_today()), id="aujourd'hui"),
        pytest.param(at(10, day=clinic_today() + timedelta(days=1)), id="demain"),
        pytest.param(
            datetime.now(UTC).replace(microsecond=0) + timedelta(hours=47, minutes=59),
            id="47 h 59",
        ),
    ],
)
def test_online_booking_needs_48_hours_notice(ask, clinic, session, start):
    assert refusal(ask(start, therapist=clinic.paul)) == (422, "too_soon")
    assert session.scalar(select(Appointment.id)) is None


def test_two_days_ahead_can_be_held(ask, clinic):
    assert ask(at(10, day=clinic_today() + timedelta(days=3))).status_code == 201


def test_taken_slot_and_its_margin_are_refused(ask, clinic, existing, session):
    existing(at(10), status="confirmed", therapist=clinic.paul)

    assert refusal(ask(at(10), therapist=clinic.paul)) == (409, "slot_unavailable")
    # 5 minutes de préparation entre deux rendez-vous.
    assert refusal(ask(at(9), therapist=clinic.paul)) == (409, "slot_unavailable")
    assert ask(at(10), therapist=clinic.lea).status_code == 201


def test_expired_hold_of_someone_else_no_longer_blocks(ask, clinic, session):
    other = add_patient(session, add_user(session, "bob@example.com"))
    add(
        session,
        Appointment(
            patient_id=other.id,
            therapist_id=clinic.paul.id,
            service_id=clinic.evaluation.id,
            during=Range(at(10), at(11), bounds="[)"),
            status="held",
            hold_expires_at=datetime.now(UTC) - timedelta(seconds=1),
            price_cents=0,
            deposit_cents=0,
            created_by=other.user_id,
        ),
    )

    assert ask(at(10), therapist=clinic.paul).status_code == 201


def test_booking_more_than_sixty_days_ahead_is_refused(ask, clinic):
    far = clinic_today() + timedelta(days=61)

    assert refusal(ask(at(10, day=far), therapist=clinic.paul)) == (422, "too_far_ahead")
    assert ask(at(10, day=far - timedelta(days=1)), therapist=clinic.paul).status_code == 201


def test_at_most_three_upcoming_appointments(ask, clinic, existing):
    existing(at(9, day=DAY + timedelta(days=1)), service=clinic.evaluation)
    existing(at(9, day=DAY + timedelta(days=2)), status="pending_payment")
    existing(at(9, day=DAY + timedelta(days=3)), status="held", hold_expires_at=at(23))

    assert refusal(ask(at(10))) == (409, "too_many_appointments")


def test_past_cancelled_and_expired_appointments_do_not_count(ask, clinic, existing):
    existing(at(9, day=clinic_today() - timedelta(days=3)), status="completed")
    existing(at(9, day=DAY + timedelta(days=1)), status="cancelled_by_patient")
    existing(at(9, day=DAY + timedelta(days=2)), status="expired")
    existing(
        at(9, day=DAY + timedelta(days=3)),
        status="held",
        hold_expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    existing(at(9, day=DAY + timedelta(days=4)), status="confirmed")
    existing(at(9, day=DAY + timedelta(days=5)), status="confirmed")

    assert ask(at(10)).status_code == 201


def test_new_patient_starts_with_an_initial_evaluation(ask, clinic):
    assert refusal(ask(at(10), service=clinic.follow_up)) == (409, "initial_evaluation_required")


@pytest.mark.parametrize("status", ["completed", "confirmed", "pending_payment"])
def test_follow_up_after_an_evaluation_is_accepted(ask, clinic, existing, status):
    existing(at(9, day=DAY - timedelta(days=1)), service=clinic.evaluation, status=status)

    assert ask(at(10), service=clinic.follow_up).status_code == 201


def test_follow_up_before_the_evaluation_is_refused(ask, clinic, existing):
    existing(at(9, day=DAY + timedelta(days=1)), service=clinic.evaluation)

    response = ask(at(10), service=clinic.follow_up)

    assert refusal(response) == (409, "initial_evaluation_required")


def test_cancelled_evaluation_does_not_count(ask, clinic, existing):
    existing(
        at(9, day=DAY - timedelta(days=1)), service=clinic.evaluation, status="cancelled_by_patient"
    )

    assert refusal(ask(at(10), service=clinic.follow_up)) == (409, "initial_evaluation_required")


def test_patient_cannot_hold_for_someone_else(ask, clinic, session):
    other = add_patient(session, add_user(session, "bob@example.com"))

    response = ask(at(10), patient_id=str(other.id))

    assert response.status_code == 422
    assert session.scalars(select(Appointment)).all() == []


def test_unknown_service_is_refused(ask):
    response = ask(at(10), service_id=str(uuid.uuid4()))

    assert response.status_code == 404


def test_start_needs_a_timezone(ask):
    assert ask(at(10).replace(tzinfo=None)).status_code == 422


@pytest.mark.parametrize("role", ["therapist", "receptionist", "admin"])
def test_only_patients_can_hold(api, clinic, session, connect, role):
    staff = connect(add_user(session, "staff@example.com", role))
    body = {"service_id": str(clinic.evaluation.id), "start": at(10).isoformat()}

    assert api.post(URL, json=body, headers=staff).status_code == 403


def test_patient_account_without_profile_is_refused(api, clinic, session, connect):
    lonely = connect(add_user(session, "seul@example.com"))
    body = {"service_id": str(clinic.evaluation.id), "start": at(10).isoformat()}

    assert refusal(api.post(URL, json=body, headers=lonely)) == (403, "no_patient_profile")


def test_holding_requires_a_connection(api, clinic):
    body = {"service_id": str(clinic.evaluation.id), "start": at(10).isoformat()}

    assert api.post(URL, json=body).status_code == 401


def test_holding_in_a_loop_is_slowed_down(ask, clinic):
    statuses = [ask(at(9 + n // 4, 15 * (n % 4))).status_code for n in range(11)]

    assert statuses[-1] == 429


def test_abandoned_hold_frees_the_slot_again(api, ask, clinic, anne, session, connect):
    """L2-02 : une plage retenue puis abandonnée redevient libre, sans tâche planifiée."""

    def paul_starts():
        query = {
            "service": clinic.evaluation.id,
            "from": DAY,
            "to": DAY,
            "therapist": clinic.paul.id,
        }
        slots = api.get("/api/v1/availability", params=query).json()["slots"]
        return {datetime.fromisoformat(slot["start"]) for slot in slots}

    held = session.get(Appointment, uuid.UUID(ask(at(10), therapist=clinic.paul).json()["id"]))
    assert at(10) not in paul_starts()

    # Dix minutes plus tard, sans paiement.
    held.hold_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()
    assert at(10) in paul_starts()

    bob = add_user(session, "bob@example.com")
    add_patient(session, bob)
    assert ask(at(10), therapist=clinic.paul, headers=connect(bob)).status_code == 201

    session.refresh(held)
    assert held.status == "expired"
    history = session.scalars(
        select(AppointmentStatusHistory)
        .where(AppointmentStatusHistory.appointment_id == held.id)
        .order_by(AppointmentStatusHistory.created_at)
    ).all()
    assert [(h.from_status, h.to_status, h.actor_id) for h in history] == [
        (None, "held", anne.user_id),
        ("held", "expired", None),
    ]


def test_any_hold_request_expires_stale_holds(ask, clinic, existing, session):
    """Même refusée, une demande libère les retenues dépassées des autres plages."""
    past = datetime.now(UTC) - timedelta(seconds=1)
    stale = existing(at(9, day=DAY + timedelta(days=3)), status="held", hold_expires_at=past)
    running = existing(
        at(9, day=DAY + timedelta(days=4)),
        status="held",
        hold_expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )

    assert refusal(ask(at(10), service=clinic.follow_up)) == (409, "initial_evaluation_required")

    session.refresh(stale)
    session.refresh(running)
    assert (stale.status, running.status) == ("expired", "held")
