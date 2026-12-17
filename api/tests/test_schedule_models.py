from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from app.models import Appointment, AvailabilityRule, Room
from app.models.schedule import RELEASED_STATUSES
from tests.factories import PATHS, add, add_patient, add_service, add_therapist, add_user

START = datetime(2027, 3, 1, 15, 0, tzinfo=UTC)


def period(offset_min=0, duration_min=30, bounds="[)") -> Range[datetime]:
    start = START + timedelta(minutes=offset_min)
    return Range(start, start + timedelta(minutes=duration_min), bounds=bounds)


@pytest.fixture
def book(session):
    """Ajoute un rendez-vous ; par défaut toujours le même thérapeute et la même heure."""
    patient = add_patient(session, add_user(session))
    service = add_service(session)
    therapist = add_therapist(session)

    def add_appointment(status="confirmed", **fields) -> Appointment:
        # Créé dans un état de départ, puis amené à l'état voulu (migration 0006).
        first, *rest = PATHS.get(status, [status])
        if rest and first == "held":
            fields.setdefault("hold_expires_at", START)
        values = {
            "patient_id": patient.id,
            "therapist_id": therapist.id,
            "service_id": service.id,
            "during": period(),
            "status": first,
            "price_cents": service.price_cents,
            "deposit_cents": service.deposit_cents,
            "created_by": patient.user_id,
        }
        appointment = add(session, Appointment(**(values | fields)))
        for step in rest:
            appointment.status = step
            session.flush()
        return appointment

    return add_appointment


@pytest.mark.parametrize(
    "second",
    [period(), period(15), period(-15), period(5, 10), period(-15, 60)],
    ids=["identique", "fin", "début", "inclus", "englobant"],
)
def test_therapist_cannot_have_overlapping_appointments(book, second):
    book()

    with pytest.raises(IntegrityError, match="ex_appointments_therapist_during"):
        book(during=second)


def test_back_to_back_appointments_are_allowed(book):
    book()
    book(during=period(30))
    book(during=period(-30))


def test_two_therapists_can_work_at_the_same_time(book, session):
    book()
    book(therapist_id=add_therapist(session, "lea").id)


def test_room_cannot_be_shared(book, session):
    room = add(session, Room(name="Salle 1"))
    book(room_id=room.id)

    with pytest.raises(IntegrityError, match="ex_appointments_room_during"):
        book(room_id=room.id, therapist_id=add_therapist(session, "lea").id)


@pytest.mark.parametrize("status", RELEASED_STATUSES)
def test_released_appointment_frees_the_slot(book, status):
    book(status=status)
    book()


@pytest.mark.parametrize("status", ["pending_payment", "confirmed", "checked_in", "completed"])
def test_active_appointment_keeps_the_slot(book, status):
    book(status=status)

    with pytest.raises(IntegrityError, match="ex_appointments_therapist_during"):
        book(status="held", hold_expires_at=START)


def test_cancelled_appointment_cannot_come_back_on_a_taken_slot(book, session):
    cancelled = book(status="cancelled_by_patient")
    book()

    cancelled.status = "confirmed"
    with pytest.raises(IntegrityError, match="ex_appointments_therapist_during"):
        session.flush()


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"status": "inconnu"}, "ck_appointments_status"),
        ({"status": "held"}, "ck_appointments_hold_expires_at"),
        ({"during": period(bounds="[]")}, "ck_appointments_during"),
        ({"during": Range(START, None)}, "ck_appointments_during"),
        ({"during": Range(empty=True)}, "ck_appointments_during"),
        ({"deposit_cents": 9001}, "ck_appointments_deposit_cents"),
    ],
    ids=["état", "retenue sans fin", "fin incluse", "sans fin", "vide", "dépôt trop élevé"],
)
def test_invalid_appointment_is_refused(book, fields, constraint):
    with pytest.raises(IntegrityError, match=constraint):
        book(**fields)


def test_service_duration_is_limited(session):
    with pytest.raises(IntegrityError, match="ck_services_duration_min"):
        add_service(session, duration_min=40)


def test_availability_must_end_after_it_starts(session):
    rule = AvailabilityRule(
        therapist_id=add_therapist(session).id,
        weekday=1,
        start_time=time(16),
        end_time=time(8),
    )
    with pytest.raises(IntegrityError, match="ck_availability_rules_end_time"):
        add(session, rule)
