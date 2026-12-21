import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy.dialects.postgresql import Range

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import (
    AvailabilityException,
    AvailabilityRule,
    TherapistService,
    User,
)
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

URL = "/api/v1/availability"
DAY = clinic_today() + timedelta(days=7)


@pytest.fixture
def clinic(session):
    """Paul et Lea offrent le même service, chaque jour de 9 h à 10 h 30."""

    class Clinic:
        service = add_service(session, duration_min=30)
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")

        def search(self, api, first=DAY, last=None, **params):
            query = {"service": self.service.id, "from": first, "to": last or first} | params
            return api.get(URL, params=query)

        def starts(self, api, therapist, **params):
            slots = self.search(api, therapist=therapist.id, **params).json()["slots"]
            return [slot["start"][11:16] for slot in slots]

        def book(self, therapist, status="confirmed", hold_expires_at=None):
            patient = add_patient(session, add_user(session))
            start = clinic_datetime(DAY, time(9))
            add_appointment(
                session,
                patient=patient,
                therapist=therapist,
                service=self.service,
                start=start,
                status=status,
                hold_expires_at=hold_expires_at,
            )

    for therapist in (Clinic.paul, Clinic.lea):
        add(session, TherapistService(therapist_id=therapist.id, service_id=Clinic.service.id))
        for weekday in range(1, 8):
            add(
                session,
                AvailabilityRule(
                    therapist_id=therapist.id,
                    weekday=weekday,
                    start_time=time(9),
                    end_time=time(10, 30),
                ),
            )
    return Clinic()


def test_visitor_sees_free_slots(api, clinic):
    body = clinic.search(api).json()

    assert body["timezone"] == "America/Toronto"
    assert {slot["therapist_id"] for slot in body["slots"]} == {
        str(clinic.paul.id),
        str(clinic.lea.id),
    }
    assert clinic.starts(api, clinic.paul) == ["09:00", "09:15", "09:30", "09:45", "10:00"]


def test_appointment_hides_its_slot_and_nothing_else(api, clinic):
    clinic.book(clinic.paul)

    assert clinic.starts(api, clinic.paul) == ["09:45", "10:00"]
    assert len(clinic.starts(api, clinic.lea)) == 5
    # R7 : rien ne dit qu'un rendez-vous existe, ni avec qui.
    assert set(clinic.search(api).json()["slots"][0]) == {"start", "end", "therapist_id"}


@pytest.mark.parametrize(
    ("status", "minutes", "free"),
    [
        ("held", 5, False),
        ("held", -1, True),
        ("pending_payment", 5, False),
        # Paiement abandonné : la plage se libère à l'échéance, comme une retenue.
        ("pending_payment", -1, True),
        ("cancelled_by_patient", None, True),
        ("no_show", None, True),
    ],
)
def test_only_active_appointments_block(api, clinic, status, minutes, free):
    expires = datetime.now(UTC) + timedelta(minutes=minutes) if minutes else None
    clinic.book(clinic.paul, status, expires)

    assert ("09:00" in clinic.starts(api, clinic.paul)) is free


def test_absence_hides_the_day(api, session, clinic):
    start = clinic_datetime(DAY, time())
    during = Range(start, start + timedelta(days=1), bounds="[)")
    add(session, AvailabilityException(therapist_id=clinic.paul.id, during=during))

    assert clinic.starts(api, clinic.paul) == []


def test_booking_stops_after_60_days(api, clinic):
    last = clinic_today() + timedelta(days=60)
    slots = clinic.search(api, last, last + timedelta(days=5)).json()["slots"]

    assert {slot["start"][:10] for slot in slots} == {str(last)}
    assert clinic.search(api, last + timedelta(days=1)).json()["slots"] == []


def test_slots_start_48_hours_ahead(api, clinic):
    today = clinic_today()
    before = datetime.now(UTC)
    slots = clinic.search(api, today, today + timedelta(days=3)).json()["slots"]

    starts = [datetime.fromisoformat(slot["start"]) for slot in slots]
    assert min(starts) >= before + timedelta(hours=48)
    # Le jour même et le lendemain sont vides ; le surlendemain et la suite restent offerts.
    days = {slot["start"][:10] for slot in slots}
    assert str(today) not in days
    assert str(today + timedelta(days=1)) not in days
    assert str(today + timedelta(days=3)) in days


def test_past_days_are_ignored(api, clinic):
    yesterday = clinic_today() - timedelta(days=1)
    assert clinic.search(api, yesterday).json()["slots"] == []


def test_therapist_must_offer_the_service(api, session, clinic):
    other = add_therapist(session, "marc")
    assert clinic.starts(api, other) == []
    assert clinic.search(api, therapist=uuid.uuid4()).json()["slots"] == []
    assert clinic.search(api, service=uuid.uuid4()).status_code == 404


def test_deactivated_therapist_has_no_slots(api, session, clinic):
    session.get_one(User, clinic.paul.user_id).is_active = False
    session.flush()
    assert clinic.starts(api, clinic.paul) == []


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [(0, 13, 200), (0, 14, 422), (1, 0, 422)],
)
def test_period_is_bounded(api, clinic, first, last, expected):
    response = clinic.search(api, DAY + timedelta(days=first), DAY + timedelta(days=last))
    assert response.status_code == expected


@pytest.mark.parametrize("value", ["demain", "1800000000", "2027-02-30", "2027-3-1"])
def test_dates_are_validated(api, clinic, value):
    assert clinic.search(api, value, DAY).status_code == 422
    assert clinic.search(api, DAY, value).status_code == 422


def test_far_dates_do_not_crash(api, clinic):
    assert clinic.search(api, "9999-12-31").json()["slots"] == []
    assert clinic.search(api, "0001-01-01").json()["slots"] == []
