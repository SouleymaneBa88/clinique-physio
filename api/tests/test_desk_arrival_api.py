"""Arrivée et absence enregistrées par l'accueil (B-FRD-03, L2-20)."""

import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import Appointment, AppointmentStatusHistory, AuditLog
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/desk/appointments"
TODAY = clinic_today()


@pytest.fixture
def receptionist(session):
    return add_user(session, "accueil@example.com", "receptionist")


@pytest.fixture
def desk(connect, receptionist):
    return connect(receptionist)


@pytest.fixture
def book(session):
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session)
    service = add_service(session)

    def create(start, status="confirmed"):
        return add_appointment(
            session,
            patient=patient,
            therapist=therapist,
            service=service,
            start=start,
            status=status,
            hold_expires_at=max(start, datetime.now(UTC)) + timedelta(minutes=10),
        )

    return create


def now_minus(minutes):
    return datetime.now(UTC) - timedelta(minutes=minutes)


def last_change(session, appointment):
    return session.scalars(
        select(AppointmentStatusHistory)
        .where(AppointmentStatusHistory.appointment_id == appointment.id)
        .order_by(AppointmentStatusHistory.created_at.desc())
        .limit(1)
    ).one()


def test_desk_checks_in_a_patient(api, session, book, desk, receptionist):
    appointment = book(clinic_datetime(TODAY, time(0, 30)))

    response = api.post(f"{API}/{appointment.id}/check-in", headers=desk)

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["status"]) == (str(appointment.id), "checked_in")
    assert body["patient_name"] == "Anne Fictive"
    session.refresh(appointment)
    assert appointment.status == "checked_in"
    change = last_change(session, appointment)
    assert (change.from_status, change.to_status) == ("confirmed", "checked_in")
    assert change.actor_id == receptionist.id
    [line] = session.scalars(select(AuditLog))
    assert (line.action, line.resource_id, line.patient_id) == (
        "appointment.check_in",
        str(appointment.id),
        appointment.patient_id,
    )


@pytest.mark.parametrize("days", [-1, 1], ids=["hier", "demain"])
def test_check_in_only_on_the_day(api, session, book, desk, days):
    appointment = book(clinic_datetime(TODAY + timedelta(days=days), time(9)))

    response = api.post(f"{API}/{appointment.id}/check-in", headers=desk)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "not_today"
    session.refresh(appointment)
    assert appointment.status == "confirmed"


@pytest.mark.parametrize("status", ["held", "pending_payment", "checked_in", "cancelled_by_clinic"])
def test_check_in_needs_a_confirmed_appointment(api, book, desk, status):
    appointment = book(clinic_datetime(TODAY, time(0, 30)), status)

    response = api.post(f"{API}/{appointment.id}/check-in", headers=desk)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "invalid_transition"


def test_desk_marks_a_no_show_after_15_minutes(api, session, book, desk, receptionist):
    appointment = book(now_minus(16))

    response = api.post(f"{API}/{appointment.id}/no-show", headers=desk)

    assert response.status_code == 200
    assert response.json()["status"] == "no_show"
    change = last_change(session, appointment)
    assert (change.from_status, change.to_status, change.actor_id) == (
        "confirmed",
        "no_show",
        receptionist.id,
    )
    [line] = session.scalars(select(AuditLog))
    assert (line.action, line.patient_id) == ("appointment.no_show", appointment.patient_id)


@pytest.mark.parametrize("minutes", [14, 0, -60], ids=["14-min", "a-l-heure", "a-venir"])
def test_no_show_refused_before_15_minutes(api, session, book, desk, minutes):
    appointment = book(now_minus(minutes))

    response = api.post(f"{API}/{appointment.id}/no-show", headers=desk)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "too_early_for_no_show"
    session.refresh(appointment)
    assert appointment.status == "confirmed"
    assert session.scalars(select(AuditLog)).all() == []


def test_patient_who_arrived_cannot_be_absent(api, book, desk):
    appointment = book(now_minus(30), "checked_in")

    response = api.post(f"{API}/{appointment.id}/no-show", headers=desk)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "invalid_transition"


@pytest.mark.parametrize("action", ["check-in", "no-show"])
def test_unknown_appointment(api, desk, action):
    response = api.post(f"{API}/{uuid.uuid4()}/{action}", headers=desk)

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "appointment_not_found"


@pytest.mark.parametrize("role", ["patient", "therapist", "admin"])
@pytest.mark.parametrize("action", ["check-in", "no-show"])
def test_only_the_desk(api, session, connect, book, role, action):
    appointment = book(now_minus(30))
    user = add_user(session, f"{role}-x@example.com", role)

    response = api.post(f"{API}/{appointment.id}/{action}", headers=connect(user))

    assert response.status_code == 403
    session.refresh(appointment)
    assert appointment.status == "confirmed"
    assert session.get_one(Appointment, appointment.id).status == "confirmed"
