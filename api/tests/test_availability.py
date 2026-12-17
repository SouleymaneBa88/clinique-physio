import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import Range

from app.models import Appointment, AuditLog, AvailabilityException, User
from app.services import availability
from tests.factories import add, add_patient, add_service, add_therapist, add_user

URL = "/api/v1/therapist/availability"
NEXT_WEEK = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(days=7)
MONDAY = {"weekday": 1, "start_time": "08:00", "end_time": "16:00"}


@pytest.fixture
def paul(session):
    return add_therapist(session, "paul")


@pytest.fixture
def headers(session, connect):
    return lambda therapist: connect(session.get_one(User, therapist.user_id))


def absence(start=NEXT_WEEK, hours=8, **fields):
    end = start + timedelta(hours=hours)
    return {"start": start.isoformat(), "end": end.isoformat()} | fields


def test_weekly_schedule_is_replaced(api, session, paul, headers):
    auth = headers(paul)
    assert api.put(URL, json={"periods": [MONDAY]}, headers=auth).status_code == 204
    friday = [
        {"weekday": 5, "start_time": "13:00", "end_time": "17:15"},
        {"weekday": 5, "start_time": "08:00", "end_time": "12:00"},
    ]
    api.put(URL, json={"periods": friday}, headers=auth)

    assert api.get(URL, headers=auth).json()["periods"] == friday[::-1]
    assert session.scalars(select(AuditLog.action)).all() == ["availability.replace"] * 2


def test_therapist_only_touches_own_availability(api, session, paul, headers):
    """Critère de B-AVL-02 : Lea ne change ni l'horaire ni les absences de Paul."""
    lea = add_therapist(session, "lea")
    api.put(URL, json={"periods": [MONDAY]}, headers=headers(paul))
    created = api.post(f"{URL}/absences", json=absence(), headers=headers(paul)).json()

    assert api.get(URL, headers=headers(lea)).json() == {"periods": [], "absences": []}
    api.put(URL, json={"periods": []}, headers=headers(lea))
    refused = api.delete(f"{URL}/absences/{created['id']}", headers=headers(lea))
    assert refused.status_code == 404
    smuggled = {"periods": [], "therapist_id": str(paul.id)}
    assert api.put(URL, json=smuggled, headers=headers(lea)).status_code == 422

    kept = api.get(URL, headers=headers(paul)).json()
    assert (kept["periods"], len(kept["absences"])) == ([MONDAY], 1)


@pytest.mark.parametrize(
    "periods",
    [
        [MONDAY | {"weekday": 0}],
        [MONDAY | {"weekday": 8}],
        [MONDAY | {"weekday": "1"}],
        [MONDAY | {"end_time": "08:00"}],
        [MONDAY | {"start_time": "08:10"}],
        [MONDAY | {"start_time": 28800}],
        [MONDAY | {"start_time": "8h"}],
        [MONDAY | {"end_time": "24:00"}],
        [MONDAY, {"weekday": 1, "start_time": "15:45", "end_time": "18:00"}],
        [MONDAY] * 29,
    ],
)
def test_invalid_schedule_is_refused(api, paul, headers, periods):
    assert api.put(URL, json={"periods": periods}, headers=headers(paul)).status_code == 422


def test_touching_periods_are_allowed(api, paul, headers):
    evening = {"weekday": 1, "start_time": "16:00", "end_time": "18:00"}
    body = {"periods": [MONDAY, evening]}
    assert api.put(URL, json=body, headers=headers(paul)).status_code == 204


def test_absence_can_be_added_and_removed(api, paul, headers):
    auth = headers(paul)
    created = api.post(f"{URL}/absences", json=absence(reason="Formation"), headers=auth)
    assert (created.status_code, created.json()["appointments_to_move"]) == (201, 0)

    listed = api.get(URL, headers=auth).json()["absences"]
    assert [a["reason"] for a in listed] == ["Formation"]
    assert listed[0]["start"][-6:] in ("-05:00", "-04:00")
    assert datetime.fromisoformat(listed[0]["start"]) == NEXT_WEEK

    url = f"{URL}/absences/{created.json()['id']}"
    assert api.delete(url, headers=auth).status_code == 204
    assert api.delete(url, headers=auth).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        absence(hours=0),
        absence(hours=-1),
        absence(hours=24 * 400),
        absence(start=NEXT_WEEK - timedelta(days=30)),
        absence(reason="x" * 201),
        absence(reason="a\0b"),
        absence() | {"start": "2027-03-01T09:00:00"},
        absence() | {"start": 1_800_000_000},
        absence() | {"start": "1800000000"},
    ],
)
def test_invalid_absence_is_refused(api, paul, headers, body):
    assert api.post(f"{URL}/absences", json=body, headers=headers(paul)).status_code == 422


def test_absence_reports_the_appointments_to_move(api, session, paul, headers):
    patient = add_patient(session, add_user(session))
    service = add_service(session)
    for hours, status in ((1, "confirmed"), (2, "cancelled_by_patient"), (30, "confirmed")):
        start = NEXT_WEEK + timedelta(hours=hours)
        add(
            session,
            Appointment(
                patient_id=patient.id,
                therapist_id=paul.id,
                service_id=service.id,
                during=Range(start, start + timedelta(minutes=30), bounds="[)"),
                status=status,
                price_cents=0,
                deposit_cents=0,
                created_by=patient.user_id,
            ),
        )

    created = api.post(f"{URL}/absences", json=absence(), headers=headers(paul)).json()
    assert created["appointments_to_move"] == 1


def test_number_of_absences_is_bounded(api, paul, headers, monkeypatch):
    monkeypatch.setattr(availability, "MAX_ABSENCES", 1)
    auth = headers(paul)
    api.post(f"{URL}/absences", json=absence(), headers=auth)
    refused = api.post(f"{URL}/absences", json=absence(), headers=auth)

    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "too_many_absences")


def test_past_absences_are_hidden(api, session, paul, headers):
    past = NEXT_WEEK - timedelta(days=30)
    during = Range(past, past + timedelta(hours=1), bounds="[)")
    add(session, AvailabilityException(therapist_id=paul.id, during=during))

    assert api.get(URL, headers=headers(paul)).json()["absences"] == []


def test_works_with_the_restricted_database_role(api, session, paul, headers):
    auth = headers(paul)
    session.execute(text("SET LOCAL ROLE clinique_api"))
    assert api.put(URL, json={"periods": [MONDAY]}, headers=auth).status_code == 204
    created = api.post(f"{URL}/absences", json=absence(), headers=auth).json()
    assert api.delete(f"{URL}/absences/{created['id']}", headers=auth).status_code == 204
    assert api.delete(f"{URL}/absences/{uuid.uuid4()}", headers=auth).status_code == 404
