import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import select, text

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import AuditLog, User
from app.models.schedule import APPOINTMENT_STATUSES
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
TODAY = clinic_today()
TOMORROW = TODAY + timedelta(days=1)


@pytest.fixture
def book(session):
    therapist = add_therapist(session)
    service = add_service(session)

    def create(patient, start, status="confirmed", therapist=therapist):
        return add_appointment(
            session,
            patient=patient,
            therapist=therapist,
            service=service,
            start=start,
            status=status,
            hold_expires_at=start,
        )

    return create


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session))


@pytest.fixture
def desk(session, connect):
    return connect(add_user(session, "accueil@example.com", "receptionist"))


def test_desk_reads_one_day_in_order(api, session, anne, book, desk):
    book(anne, clinic_datetime(TOMORROW, time(14)))
    book(anne, clinic_datetime(TOMORROW, time(9)))
    book(anne, clinic_datetime(TOMORROW + timedelta(days=1), time(9)))

    body = api.get(f"{API}/desk/schedule?date={TOMORROW}", headers=desk).json()
    assert [a["start"][11:16] for a in body["appointments"]] == ["09:00", "14:00"]
    first = body["appointments"][0]
    assert (first["patient_name"], first["therapist_name"]) == ("Anne Fictive", "Paul Fictif")
    [line] = session.scalars(select(AuditLog))
    assert (line.action, line.resource_id) == ("desk.schedule_read", str(TOMORROW))


def test_day_is_the_clinic_day(api, anne, book, desk):
    """23 h 30 à Montréal est déjà le lendemain en temps universel."""
    book(anne, clinic_datetime(TOMORROW, time(23, 30)))

    def count(day):
        response = api.get(f"{API}/desk/schedule?date={day}", headers=desk)
        return len(response.json()["appointments"])

    assert (count(TOMORROW), count(TOMORROW + timedelta(days=1))) == (1, 0)


def test_desk_schedule_has_nothing_private_or_clinical(api, anne, book, desk):
    book(anne, clinic_datetime(TOMORROW, time(9)))
    body = api.get(f"{API}/desk/schedule?date={TOMORROW}", headers=desk)

    assert "date_of_birth" not in body.text
    assert "emergency" not in body.text


@pytest.mark.parametrize(
    "query", ["", "?date=demain", "?date=1800000000", "?date=2027-02-30", "?date=9999-12-31"]
)
def test_date_is_required_and_checked(api, desk, query):
    assert api.get(f"{API}/desk/schedule{query}", headers=desk).status_code == 422


def test_patient_sees_only_own_appointments(api, session, anne, book, connect):
    """Anne ne voit pas les rendez-vous de Marc, même en ajoutant un paramètre."""
    marc = add_patient(session, add_user(session, "marc@example.com"))
    mine = book(anne, clinic_datetime(TOMORROW, time(9)))
    book(marc, clinic_datetime(TOMORROW, time(11)))

    headers = connect(session.get_one(User, anne.user_id))
    for query in ("", f"?patient_id={marc.id}", f"?user_id={marc.user_id}"):
        body = api.get(f"{API}/me/appointments{query}", headers=headers).json()
        assert [a["id"] for a in body["items"]] == [str(mine.id)]
        assert body["total"] == 1


def test_upcoming_and_past_are_separate(api, session, anne, book, connect):
    now = datetime.now(UTC)
    book(anne, now - timedelta(days=2), "completed")
    book(anne, now - timedelta(days=9), "no_show")
    current = book(anne, now - timedelta(minutes=10), "checked_in")
    later = book(anne, now + timedelta(days=3))
    headers = connect(session.get_one(User, anne.user_id))

    def read(query):
        return api.get(f"{API}/me/appointments?{query}", headers=headers).json()

    upcoming = [a["id"] for a in read("period=upcoming")["items"]]
    assert upcoming == [str(current.id), str(later.id)]
    assert [a["status"] for a in read("period=past")["items"]] == ["completed", "no_show"]
    page = read("period=past&limit=1&offset=1")
    assert (page["total"], page["items"][0]["status"]) == (2, "no_show")


@pytest.mark.parametrize("status", APPOINTMENT_STATUSES)
def test_unpaid_slots_are_not_appointments(api, session, anne, book, connect, desk, status):
    book(anne, clinic_datetime(TOMORROW, time(9)), status)
    shown = status not in ("held", "pending_payment", "expired")
    headers = connect(session.get_one(User, anne.user_id))

    mine = api.get(f"{API}/me/appointments", headers=headers).json()["total"]
    day = api.get(f"{API}/desk/schedule?date={TOMORROW}", headers=desk).json()["appointments"]
    assert (mine, len(day)) == (shown, shown)


def test_patient_without_profile_is_refused(api, session, connect):
    headers = connect(add_user(session, "sans-profil@example.com"))
    response = api.get(f"{API}/me/appointments", headers=headers)
    assert response.json()["detail"]["code"] == "no_patient_profile"


def test_works_with_the_restricted_database_role(api, session, desk):
    session.execute(text("SET LOCAL ROLE clinique_api"))
    assert api.get(f"{API}/desk/schedule?date={TODAY}", headers=desk).status_code == 200


def test_patient_reads_one_of_their_appointments(api, session, anne, book, connect):
    headers = connect(session.get_one(User, anne.user_id))
    confirmed = book(anne, clinic_datetime(TOMORROW, time(9)))
    held = book(anne, clinic_datetime(TOMORROW, time(11)), "held")

    body = api.get(f"{API}/me/appointments/{confirmed.id}", headers=headers).json()
    assert (body["id"], body["status"], body["therapist_name"]) == (
        str(confirmed.id),
        "confirmed",
        "Paul Fictif",
    )
    # Une retenue non payée n'est pas encore un rendez-vous.
    assert api.get(f"{API}/me/appointments/{held.id}", headers=headers).status_code == 404


def test_patient_account_without_profile_cannot_read_an_appointment(api, session, connect):
    headers = connect(add_user(session, "seul@example.com"))

    response = api.get(f"{API}/me/appointments/{uuid.uuid4()}", headers=headers)

    assert (response.status_code, response.json()["detail"]["code"]) == (403, "no_patient_profile")
