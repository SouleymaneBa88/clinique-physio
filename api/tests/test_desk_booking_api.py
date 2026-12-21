"""Réservation, report et annulation par l'accueil ; recherche de patient (B-FRD-02, L2-19)."""

import uuid
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    AuditLog,
    AvailabilityRule,
    Patient,
    Room,
    TherapistService,
)
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/desk"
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
def receptionist(session):
    return add_user(session, "accueil@example.com", "receptionist")


@pytest.fixture
def desk(connect, receptionist):
    return connect(receptionist)


@pytest.fixture
def book(api, clinic, anne, desk):
    def send(start, service=None, therapist=None, patient=None, **extra):
        body = {
            "patient_id": str((patient or anne).id),
            "service_id": str((service or clinic.evaluation).id),
            "start": start.isoformat(),
        }
        if therapist:
            body["therapist_id"] = str(therapist.id)
        return api.post(f"{API}/appointments", json=body | extra, headers=desk)

    return send


@pytest.fixture
def existing(session, anne, clinic):
    """Rendez-vous déjà au dossier d'Anne, réservé par elle en ligne."""

    def create(start, service=None, status="confirmed", therapist=None):
        return add_appointment(
            session,
            patient=anne,
            therapist=therapist or clinic.lea,
            service=service or clinic.evaluation,
            start=start,
            status=status,
            hold_expires_at=start,
        )

    return create


def refusal(response):
    return response.status_code, response.json()["detail"]["code"]


def actions(session):
    return [line.action for line in session.scalars(select(AuditLog).order_by(AuditLog.id))]


# Recherche de patient


@pytest.fixture
def patients(session, anne):
    bob = add_patient(session, add_user(session, "bob@example.com"))
    bob.first_name, bob.last_name = "Bob", "Tremblay"
    bob.phone, bob.date_of_birth = "(438) 555-0199", date(1985, 1, 2)
    zoe = add_patient(session, add_user(session, "zoe@example.com"))
    zoe.first_name, zoe.last_name = "Zoé", "Fictive_Bis"
    zoe.phone = "514 555 0177"
    session.flush()
    return anne, bob, zoe


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("fictive", ["Anne", "Zoé"]),
        ("ANNE fict", ["Anne"]),
        ("tremb", ["Bob"]),
        ("4385550199", ["Bob"]),
        ("555-01", ["Anne", "Zoé", "Bob"]),
        ("514 555 0177", ["Zoé"]),
        ("1985-01-02", ["Bob"]),
        ("1990-05-17", ["Anne", "Zoé"]),
        ("personne", []),
        ("_b", ["Zoé"]),
    ],
)
def test_desk_searches_patients(api, desk, patients, query, expected):
    response = api.get(f"{API}/patients", params={"q": query}, headers=desk)

    assert response.status_code == 200
    body = response.json()
    assert [p["first_name"] for p in body["items"]] == expected
    assert body["total"] == len(expected)


def test_search_result_has_no_clinical_data(api, session, desk, patients):
    [found] = api.get(f"{API}/patients", params={"q": "tremblay"}, headers=desk).json()["items"]

    assert set(found) == {"id", "first_name", "last_name", "date_of_birth", "phone", "email"}
    assert found["email"] == "bob@example.com"
    [line] = session.scalars(select(AuditLog))
    assert (line.action, line.patient_id, line.resource_id) == ("desk.patient_search", None, None)


def test_search_is_paged(api, desk, patients):
    body = api.get(
        f"{API}/patients", params={"q": "555", "limit": 2, "offset": 2}, headers=desk
    ).json()

    assert body["total"] == 3
    assert [p["first_name"] for p in body["items"]] == ["Bob"]


@pytest.mark.parametrize("query", ["a", "x" * 101])
def test_search_needs_a_reasonable_query(api, desk, query):
    assert api.get(f"{API}/patients", params={"q": query}, headers=desk).status_code == 422


# Réservation au téléphone


def test_desk_is_not_bound_by_the_48_hours_notice(book, clinic):
    # Au téléphone, l'accueil peut proposer une plage du lendemain (BOOKING_NOTICE).
    tomorrow = clinic_today() + timedelta(days=1)

    assert book(at(10, day=tomorrow), therapist=clinic.paul).status_code == 201


def test_phone_booking_is_confirmed_with_deposit_due_at_arrival(
    api, session, book, clinic, anne, receptionist
):
    response = book(at(10), therapist=clinic.paul)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "confirmed"
    assert body["deposit_due_at_arrival"] is True
    assert body["deposit_cents"] == clinic.evaluation.deposit_cents
    assert (body["patient_name"], body["therapist_name"]) == ("Anne Fictive", "Paul Fictif")
    appointment = session.get_one(Appointment, uuid.UUID(body["id"]))
    assert appointment.hold_expires_at is None
    assert appointment.created_by == receptionist.id
    [change] = session.scalars(
        select(AppointmentStatusHistory).where(
            AppointmentStatusHistory.appointment_id == appointment.id
        )
    )
    assert (change.from_status, change.to_status, change.actor_id) == (
        None,
        "confirmed",
        receptionist.id,
    )
    [line] = session.scalars(select(AuditLog))
    assert (line.action, line.patient_id) == ("appointment.book", anne.id)


def test_online_booking_has_no_deposit_due_at_arrival(api, desk, existing):
    existing(at(10))

    [row] = api.get(f"{API}/schedule", params={"date": str(DAY)}, headers=desk).json()[
        "appointments"
    ]
    assert row["deposit_due_at_arrival"] is False


def test_without_therapist_the_first_free_one_is_chosen(book, clinic, existing):
    existing(at(10), therapist=clinic.lea)

    body = book(at(10)).json()

    assert body["therapist_id"] == str(clinic.paul.id)


def test_phone_booking_follows_the_same_rules(book, clinic, existing):
    existing(at(10), therapist=clinic.paul)

    assert refusal(book(at(10), therapist=clinic.paul)) == (409, "slot_unavailable")
    assert refusal(book(at(8))) == (409, "slot_unavailable")
    far = at(10, day=clinic_today() + timedelta(days=61))
    assert refusal(book(far)) == (422, "too_far_ahead")


def test_follow_up_needs_an_evaluation_first(book, clinic):
    assert refusal(book(at(10), service=clinic.follow_up)) == (
        409,
        "initial_evaluation_required",
    )


def test_at_most_three_upcoming_appointments(book, clinic, existing):
    for hour in (9, 11, 13):
        existing(at(hour))

    assert refusal(book(at(15), service=clinic.follow_up)) == (409, "too_many_appointments")


@pytest.mark.parametrize("field", ["patient_id", "service_id"])
def test_unknown_patient_or_service(book, field):
    response = book(at(10), **{field: str(uuid.uuid4())})

    assert response.status_code == 404


# Report


def test_desk_reschedules_an_appointment(api, session, desk, clinic, existing):
    appointment = existing(at(10))
    room = add(session, Room(name="Salle 1"))
    appointment.room_id = room.id
    session.flush()

    response = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": at(10, 30).isoformat()},
        headers=desk,
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["status"]) == (str(appointment.id), "confirmed")
    assert body["start"][11:16] == "10:30"
    assert body["end"][11:16] == "11:30"
    assert body["therapist_id"] == str(clinic.lea.id)
    assert body["room"] is None
    assert actions(session) == ["appointment.reschedule"]


def test_reschedule_to_another_therapist(api, desk, clinic, existing):
    appointment = existing(at(10))

    body = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": at(14).isoformat(), "therapist_id": str(clinic.paul.id)},
        headers=desk,
    ).json()

    assert body["therapist_id"] == str(clinic.paul.id)


def test_reschedule_to_a_taken_slot_is_refused(api, session, desk, clinic, existing):
    appointment = existing(at(10))
    other = add_patient(session, add_user(session, "bob@example.com"))
    add_appointment(
        session,
        patient=other,
        therapist=clinic.lea,
        service=clinic.evaluation,
        start=at(14),
    )

    response = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": at(14).isoformat()},
        headers=desk,
    )

    assert refusal(response) == (409, "slot_unavailable")
    session.refresh(appointment)
    assert appointment.during.lower == at(10)


def test_evaluation_cannot_move_after_a_follow_up(api, session, desk, clinic, existing):
    evaluation = existing(at(10))
    existing(at(13), service=clinic.follow_up)

    response = api.post(
        f"{API}/appointments/{evaluation.id}/reschedule",
        json={"start": at(15).isoformat()},
        headers=desk,
    )

    assert refusal(response) == (409, "initial_evaluation_required")
    session.refresh(evaluation)
    assert evaluation.during.lower == at(10)


@pytest.mark.parametrize("status", ["held", "checked_in", "cancelled_by_clinic"])
def test_only_confirmed_appointments_are_rescheduled(api, desk, existing, status):
    appointment = existing(at(10), status=status)

    response = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": at(14).isoformat()},
        headers=desk,
    )

    assert refusal(response) == (409, "not_reschedulable")


def test_started_appointment_cannot_be_moved(api, desk, existing):
    appointment = existing(datetime.now(UTC) - timedelta(minutes=5))

    response = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": at(14).isoformat()},
        headers=desk,
    )

    assert refusal(response) == (409, "appointment_started")


def test_reschedule_too_far_ahead(api, desk, existing):
    appointment = existing(at(10))
    far = at(10, day=clinic_today() + timedelta(days=61))

    response = api.post(
        f"{API}/appointments/{appointment.id}/reschedule",
        json={"start": far.isoformat()},
        headers=desk,
    )

    assert refusal(response) == (422, "too_far_ahead")


# Annulation


@pytest.mark.parametrize("by", ["patient", "clinic"])
def test_desk_cancels(api, session, desk, existing, receptionist, by):
    appointment = existing(at(10))

    response = api.post(
        f"{API}/appointments/{appointment.id}/cancel",
        json={"requested_by": by},
        headers=desk,
    )

    assert response.status_code == 200
    assert response.json()["status"] == f"cancelled_by_{by}"
    change = session.scalars(
        select(AppointmentStatusHistory)
        .where(AppointmentStatusHistory.appointment_id == appointment.id)
        .order_by(AppointmentStatusHistory.created_at.desc())
        .limit(1)
    ).one()
    assert change.actor_id == receptionist.id
    assert actions(session) == ["appointment.cancel"]


def test_started_appointment_cannot_be_cancelled(api, desk, existing):
    appointment = existing(datetime.now(UTC) - timedelta(minutes=5))

    response = api.post(
        f"{API}/appointments/{appointment.id}/cancel",
        json={"requested_by": "patient"},
        headers=desk,
    )

    assert refusal(response) == (409, "appointment_started")


def test_cancel_twice_is_refused(api, desk, existing):
    appointment = existing(at(10), status="cancelled_by_patient")

    response = api.post(
        f"{API}/appointments/{appointment.id}/cancel",
        json={"requested_by": "clinic"},
        headers=desk,
    )

    assert refusal(response) == (409, "invalid_transition")


@pytest.mark.parametrize("action", ["reschedule", "cancel"])
def test_unknown_appointment(api, desk, action):
    body = {"start": at(10).isoformat()} if action == "reschedule" else {"requested_by": "clinic"}

    response = api.post(f"{API}/appointments/{uuid.uuid4()}/{action}", json=body, headers=desk)

    assert refusal(response) == (404, "appointment_not_found")


@pytest.mark.parametrize("role", ["patient", "therapist", "admin"])
def test_only_the_desk_books(api, session, connect, clinic, anne, role):
    user = add_user(session, f"{role}-x@example.com", role)
    body = {
        "patient_id": str(anne.id),
        "service_id": str(clinic.evaluation.id),
        "start": at(10).isoformat(),
    }

    assert api.post(f"{API}/appointments", json=body, headers=connect(user)).status_code == 403
    assert api.get(f"{API}/patients?q=anne", headers=connect(user)).status_code == 403
    assert session.scalars(select(Patient)).all()
