import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Appointment, AppointmentStatusHistory
from app.services import booking
from app.services.booking import (
    HOLD_DURATION,
    SlotUnavailableError,
    expire_stale_holds,
    hold_slot,
)
from tests.conftest import TEST_DATABASE_URL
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


def stale_holds(session, count, patient, therapist, service):
    """Retenues dépassées, une heure d'écart entre chacune."""
    past = datetime.now(UTC) - timedelta(seconds=1)
    holds = []
    for n in range(count):
        appointment = hold_slot(
            session,
            patient_id=patient.id,
            therapist_id=therapist.id,
            service=service,
            start=START + timedelta(hours=n),
            created_by=patient.user_id,
        )
        appointment.hold_expires_at = past
        holds.append(appointment)
    session.flush()
    return holds


def test_sweep_expires_a_limited_batch_oldest_first(session, monkeypatch):
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session)
    service = add_service(session)
    holds = stale_holds(session, 3, patient, therapist, service)
    holds[2].hold_expires_at -= timedelta(minutes=1)
    session.flush()
    monkeypatch.setattr(booking, "SWEEP_BATCH", 2)

    assert expire_stale_holds(session, datetime.now(UTC)) == 2

    for hold in holds:
        session.refresh(hold)
    assert [h.status for h in holds] == ["expired", "held", "expired"]
    assert expire_stale_holds(session, datetime.now(UTC)) == 1
    assert expire_stale_holds(session, datetime.now(UTC)) == 0


def test_sweep_skips_holds_another_request_is_using():
    """Deux ménages simultanés : le second saute la ligne au lieu d'attendre."""
    engine = create_engine(TEST_DATABASE_URL)
    try:
        with Session(engine) as setup:
            patient = add_patient(setup, add_user(setup))
            first, second = stale_holds(setup, 2, patient, add_therapist(setup), add_service(setup))
            setup.commit()
            ids = (first.id, second.id)
        with Session(engine) as busy, Session(engine) as sweeper:
            busy.execute(select(Appointment.id).where(Appointment.id == ids[0]).with_for_update())
            # Attendre ferait échouer le test au lieu de le bloquer.
            sweeper.execute(text("SET LOCAL lock_timeout = '2s'"))
            assert expire_stale_holds(sweeper, datetime.now(UTC)) == 1
            sweeper.commit()
            busy.rollback()
            query = select(Appointment.id, Appointment.status).where(Appointment.id.in_(ids))
            statuses = {id_: status for id_, status in busy.execute(query)}
        assert statuses == {ids[0]: "held", ids[1]: "expired"}
    finally:
        with Session(engine) as session:
            # Base de test seulement : le déclencheur du journal refuserait ce nettoyage.
            session.execute(text("SET LOCAL session_replication_role = replica"))
            session.execute(text("TRUNCATE users, services CASCADE"))
            session.commit()
        engine.dispose()
