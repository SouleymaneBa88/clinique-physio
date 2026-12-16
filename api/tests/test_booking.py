import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Appointment, AppointmentStatusHistory
from app.services.booking import HOLD_DURATION, SlotUnavailableError, hold_slot
from tests.factories import add_patient, add_service, add_therapist, add_user

START = datetime(2027, 3, 1, 15, 0, tzinfo=UTC)


@pytest.fixture
def hold(session):
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session)
    service = add_service(session, duration_min=45)
    session.commit()

    def hold_at(start=START) -> Appointment:
        return hold_slot(
            session,
            patient_id=patient.id,
            therapist_id=therapist.id,
            service=service,
            start=start,
            created_by=patient.user_id,
        )

    return hold_at


def test_slot_is_held_for_ten_minutes(hold, session):
    before = datetime.now(UTC)
    appointment = hold()

    assert appointment.status == "held"
    assert appointment.during.upper - appointment.during.lower == timedelta(minutes=45)
    assert before + HOLD_DURATION <= appointment.hold_expires_at
    assert appointment.hold_expires_at <= datetime.now(UTC) + HOLD_DURATION
    history = session.scalars(select(AppointmentStatusHistory)).one()
    assert (history.from_status, history.to_status) == (None, "held")
    assert history.actor_id == appointment.created_by


def test_taken_slot_is_refused_and_leaves_nothing_behind(hold, session):
    hold()

    with pytest.raises(SlotUnavailableError):
        hold(START + timedelta(minutes=30))
    assert len(session.scalars(select(Appointment)).all()) == 1


def test_expired_hold_frees_the_slot(hold, session):
    first = hold()
    first.hold_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()

    second = hold()

    session.refresh(first)
    assert (first.status, second.status) == ("expired", "held")
    expiry = session.scalars(
        select(AppointmentStatusHistory).where(AppointmentStatusHistory.to_status == "expired")
    ).one()
    assert expiry.appointment_id == first.id
    assert expiry.actor_id is None


def test_other_database_errors_are_not_hidden(session):
    therapist = add_therapist(session)
    service = add_service(session)
    session.commit()

    with pytest.raises(IntegrityError, match="fk_appointments_patient_id"):
        hold_slot(
            session,
            patient_id=uuid.uuid4(),
            therapist_id=therapist.id,
            service=service,
            start=START,
            created_by=therapist.user_id,
        )
