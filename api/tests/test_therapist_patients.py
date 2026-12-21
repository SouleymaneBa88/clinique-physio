"""Patients du thérapeute, historique et horaire (B-CLN-01, L2-11)."""

import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import AuditLog, CareAssignment, User
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/therapist"
NOW = datetime.now(UTC)
TOMORROW = clinic_today() + timedelta(days=1)


@pytest.fixture
def clinic(session, connect):
    """Paul suit Anne (visites) et Chloé (assignée). Lea suit Bob. Dan n'a qu'une retenue."""

    class Clinic:
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")
        service = add_service(session)
        admin = add_user(session, "admin@example.com", "admin")

        def patient(self, first, last):
            patient = add_patient(session, add_user(session, f"{first.lower()}@example.com"))
            patient.first_name, patient.last_name = first, last
            return patient

        def book(self, patient, therapist, start, status="confirmed"):
            return add_appointment(
                session,
                patient=patient,
                therapist=therapist,
                service=self.service,
                start=start,
                status=status,
            )

        def headers(self, therapist):
            return connect(session.get_one(User, therapist.user_id))

    clinic = Clinic()
    clinic.anne = clinic.patient("Anne", "Tremblay")
    clinic.bob = clinic.patient("Bob", "Gagnon")
    clinic.chloe = clinic.patient("Chloé", "Roy")
    clinic.dan = clinic.patient("Dan", "Côté")
    add(
        session,
        CareAssignment(
            therapist_id=clinic.paul.id, patient_id=clinic.chloe.id, assigned_by=clinic.admin.id
        ),
    )
    return clinic


def actions(session):
    return [line.action for line in session.scalars(select(AuditLog).order_by(AuditLog.id))]


def test_therapist_lists_only_patients_in_care(api, session, clinic):
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=2))
    clinic.book(clinic.bob, clinic.lea, NOW + timedelta(days=2))
    clinic.book(clinic.dan, clinic.paul, NOW + timedelta(days=3), "held")

    body = api.get(f"{API}/patients", headers=clinic.headers(clinic.paul)).json()

    assert [p["last_name"] for p in body["items"]] == ["Roy", "Tremblay"]
    assert body["total"] == 2
    # Liste minimale : rien pour joindre le patient ni de contact d'urgence.
    assert set(body["items"][0]) == {
        "id",
        "first_name",
        "last_name",
        "date_of_birth",
        "last_visit",
        "next_visit",
    }
    lea = api.get(f"{API}/patients", headers=clinic.headers(clinic.lea)).json()
    assert [p["first_name"] for p in lea["items"]] == ["Bob"]
    assert actions(session) == ["therapist.patients_read"] * 2


def test_last_and_next_visit_are_with_this_therapist(api, clinic):
    last = NOW - timedelta(days=10)
    following = NOW + timedelta(days=5)
    clinic.book(clinic.anne, clinic.paul, last, "completed")
    clinic.book(clinic.anne, clinic.paul, NOW - timedelta(days=3), "cancelled_by_patient")
    clinic.book(clinic.anne, clinic.paul, following)
    clinic.book(clinic.anne, clinic.lea, NOW + timedelta(days=1))

    anne = api.get(f"{API}/patients", headers=clinic.headers(clinic.paul)).json()["items"][1]

    assert abs(datetime.fromisoformat(anne["last_visit"]) - last) < timedelta(seconds=1)
    assert abs(datetime.fromisoformat(anne["next_visit"]) - following) < timedelta(seconds=1)


def test_patient_list_is_paged(api, clinic):
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=2))

    body = api.get(
        f"{API}/patients", params={"limit": 1, "offset": 1}, headers=clinic.headers(clinic.paul)
    ).json()

    assert ([p["first_name"] for p in body["items"]], body["total"]) == (["Anne"], 2)


def test_history_shows_every_visit_of_a_patient_in_care(api, session, clinic):
    clinic.book(clinic.anne, clinic.paul, NOW - timedelta(days=20), "completed")
    clinic.book(clinic.anne, clinic.lea, NOW - timedelta(days=10), "no_show")
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=4), "cancelled_by_patient")
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=6))
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=8), "held")
    clinic.book(clinic.anne, clinic.paul, NOW + timedelta(days=9), "expired")

    response = api.get(
        f"{API}/patients/{clinic.anne.id}/appointments", headers=clinic.headers(clinic.paul)
    )

    body = response.json()
    assert [v["status"] for v in body["items"]] == [
        "confirmed",
        "cancelled_by_patient",
        "no_show",
        "completed",
    ]
    assert body["items"][2]["therapist_name"] == "Lea Fictif"
    # Seuls les rendez-vous de Paul sont les siens : lui seul en écrit la note.
    assert [v["mine"] for v in body["items"]] == [True, True, False, True]
    assert actions(session) == ["patient.history_read"]


def test_history_of_another_therapists_patient_is_refused(api, session, clinic):
    clinic.book(clinic.bob, clinic.lea, NOW + timedelta(days=2))
    headers = clinic.headers(clinic.paul)

    refused = api.get(f"{API}/patients/{clinic.bob.id}/appointments", headers=headers)
    unknown = api.get(f"{API}/patients/{uuid.uuid4()}/appointments", headers=headers)

    assert refused.status_code == 404
    assert refused.text == unknown.text
    assert actions(session) == ["patient.history_read_denied"]


def test_schedule_shows_only_own_appointments_of_the_day(api, session, clinic):
    clinic.book(clinic.anne, clinic.paul, clinic_datetime(TOMORROW, time(14)))
    clinic.book(clinic.chloe, clinic.paul, clinic_datetime(TOMORROW, time(9)))
    clinic.book(clinic.dan, clinic.paul, clinic_datetime(TOMORROW, time(11)), "held")
    clinic.book(clinic.bob, clinic.lea, clinic_datetime(TOMORROW, time(10)))
    clinic.book(clinic.anne, clinic.paul, clinic_datetime(TOMORROW + timedelta(days=1), time(9)))

    body = api.get(
        f"{API}/schedule", params={"date": str(TOMORROW)}, headers=clinic.headers(clinic.paul)
    ).json()

    assert body["date"] == str(TOMORROW)
    assert [(a["start"][11:16], a["patient_name"]) for a in body["appointments"]] == [
        ("09:00", "Chloé Roy"),
        ("14:00", "Anne Tremblay"),
    ]
    assert actions(session) == ["therapist.schedule_read"]


def test_schedule_refuses_a_day_too_far_away(api, clinic):
    far = clinic_today() + timedelta(days=366 * 3)

    response = api.get(
        f"{API}/schedule", params={"date": str(far)}, headers=clinic.headers(clinic.paul)
    )

    assert (response.status_code, response.json()["detail"]["code"]) == (422, "invalid_day")


def test_therapist_account_without_profile_is_refused(api, session, connect):
    lonely = connect(add_user(session, "seul@example.com", "therapist"))

    for path in ("/patients", f"/schedule?date={TOMORROW}"):
        response = api.get(API + path, headers=lonely)
        assert (response.status_code, response.json()["detail"]["code"]) == (
            403,
            "no_therapist_profile",
        )
