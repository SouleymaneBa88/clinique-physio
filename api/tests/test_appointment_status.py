"""Machine à états du rendez-vous (B-BKG-05) : code et base de données."""

import importlib.util
from datetime import UTC, datetime, timedelta
from itertools import permutations
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from app.models import Appointment, AppointmentStatusHistory
from app.models.schedule import APPOINTMENT_STATUSES
from app.services.appointment_status import (
    INITIAL,
    SYSTEM,
    TRANSITIONS,
    InvalidTransitionError,
    TransitionNotAllowedError,
    change_status,
    check_creation,
)
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

START = datetime(2027, 3, 1, 15, 0, tzinfo=UTC)
MIGRATION = Path(__file__).parents[1] / "alembic" / "versions" / "0006_machine_etats.py"


def load_migration():
    spec = importlib.util.spec_from_file_location("machine_etats", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def clinic(session):
    class Clinic:
        patient = add_patient(session, add_user(session))
        therapist = add_therapist(session)
        service = add_service(session)
        desk = add_user(session, "accueil@example.com", "receptionist")

        def book(self, status="held"):
            return add_appointment(
                session,
                patient=self.patient,
                therapist=self.therapist,
                service=self.service,
                start=START,
                status=status,
            )

    return Clinic()


def history(session, appointment):
    rows = session.scalars(
        select(AppointmentStatusHistory)
        .where(AppointmentStatusHistory.appointment_id == appointment.id)
        .order_by(AppointmentStatusHistory.created_at, AppointmentStatusHistory.id)
    )
    return [(row.from_status, row.to_status, row.actor_id) for row in rows]


def test_database_and_code_share_the_same_machine():
    migration = load_migration()

    assert set(migration.INITIAL) == set(INITIAL)
    assert set(migration.TRANSITIONS) == set(TRANSITIONS)


def test_every_status_is_reachable_and_known():
    reachable = set(INITIAL) | {after for _, after in TRANSITIONS}
    assert reachable == set(APPOINTMENT_STATUSES)


def test_main_path_is_recorded_with_each_author(session, clinic):
    appointment = clinic.book("held")
    therapist_user = clinic.therapist.user_id

    change_status(
        session, appointment, "pending_payment", actor=clinic.patient.user_id, role="patient"
    )
    change_status(session, appointment, "confirmed", actor=None, role=SYSTEM)
    change_status(session, appointment, "checked_in", actor=clinic.desk.id, role="receptionist")
    change_status(session, appointment, "completed", actor=therapist_user, role="therapist")

    assert history(session, appointment) == [
        (None, "held", None),
        ("held", "pending_payment", clinic.patient.user_id),
        ("pending_payment", "confirmed", None),
        ("confirmed", "checked_in", clinic.desk.id),
        ("checked_in", "completed", therapist_user),
    ]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("held", "confirmed"),
        ("held", "completed"),
        ("confirmed", "held"),
        ("confirmed", "completed"),
        ("completed", "cancelled_by_patient"),
        ("cancelled_by_patient", "confirmed"),
        ("expired", "held"),
        ("no_show", "checked_in"),
    ],
)
def test_forbidden_transition_is_refused_and_leaves_no_trace(session, clinic, before, after):
    appointment = clinic.book(before)
    recorded = history(session, appointment)

    with pytest.raises(InvalidTransitionError):
        change_status(session, appointment, after, actor=clinic.desk.id, role="receptionist")

    assert appointment.status == before
    assert history(session, appointment) == recorded


@pytest.mark.parametrize(
    ("before", "after", "role"),
    [
        ("held", "pending_payment", "receptionist"),
        ("held", "expired", "patient"),
        ("pending_payment", "confirmed", "patient"),
        ("confirmed", "checked_in", "patient"),
        ("confirmed", "cancelled_by_clinic", "patient"),
        ("confirmed", "no_show", "therapist"),
        ("checked_in", "completed", "patient"),
    ],
)
def test_role_must_be_allowed_for_the_transition(session, clinic, before, after, role):
    appointment = clinic.book(before)

    with pytest.raises(TransitionNotAllowedError):
        change_status(session, appointment, after, actor=clinic.desk.id, role=role)
    assert appointment.status == before


@pytest.mark.parametrize(
    ("status", "role", "error"),
    [
        ("held", "patient", None),
        ("confirmed", "receptionist", None),
        ("confirmed", "patient", TransitionNotAllowedError),
        ("completed", "receptionist", InvalidTransitionError),
    ],
)
def test_creation_starts_in_an_initial_status(status, role, error):
    if error is None:
        check_creation(status, role)
    else:
        with pytest.raises(error):
            check_creation(status, role)


@pytest.mark.parametrize(("before", "after"), list(permutations(APPOINTMENT_STATUSES, 2)), ids=str)
def test_database_refuses_every_other_transition(session, clinic, before, after):
    """Même sans passer par le code, PostgreSQL garde la machine à états."""
    appointment = clinic.book(before)
    appointment.status = after

    if (before, after) in TRANSITIONS:
        session.flush()
        assert history(session, appointment)[-1][:2] == (before, after)
    else:
        # Revenir à « held » ou « pending_payment » sans échéance est déjà refusé par une
        # contrainte.
        refused = (
            "transition interdite|ck_appointments_hold_expires_at"
            "|ck_appointments_payment_expires_at"
        )
        with pytest.raises(IntegrityError, match=refused):
            with session.begin_nested():
                session.flush()


@pytest.mark.parametrize("status", sorted(set(APPOINTMENT_STATUSES) - set(INITIAL)))
def test_database_refuses_to_create_a_finished_appointment(session, clinic, status):
    appointment = Appointment(
        patient_id=clinic.patient.id,
        therapist_id=clinic.therapist.id,
        service_id=clinic.service.id,
        during=Range(START, START + timedelta(minutes=30), bounds="[)"),
        status=status,
        hold_expires_at=START,
        price_cents=0,
        deposit_cents=0,
        created_by=clinic.patient.user_id,
    )

    with pytest.raises(IntegrityError, match="créé dans l'état"):
        with session.begin_nested():
            add(session, appointment)


def test_unchanged_status_writes_no_history(session, clinic):
    appointment = clinic.book("confirmed")
    appointment.status = "confirmed"
    appointment.price_cents += 1
    session.flush()

    assert history(session, appointment) == [(None, "confirmed", None)]
