from collections import Counter
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core.clinic_time import CLINIC_TIMEZONE, clinic_today
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    AvailabilityRule,
    Consent,
    Exercise,
    Patient,
    Room,
    Service,
    Therapist,
    User,
)
from scripts import seed as seed_script
from scripts.seed import seed

PASSWORD = "mot-de-passe-de-test"
TABLES = (User, Therapist, Patient, Service, Room, Consent, AvailabilityRule, Exercise)
TABLES += (Appointment, AppointmentStatusHistory)


@pytest.fixture(autouse=True)
def fast_hash(monkeypatch):
    # Argon2 est lent par conception ; son réglage n'est pas l'objet de ces tests.
    monkeypatch.setattr(seed_script, "hash_password", lambda password: "empreinte")


def count_rows(session) -> dict[str, int]:
    return {t.__tablename__: session.scalar(select(func.count()).select_from(t)) for t in TABLES}


def test_seed_creates_the_expected_clinic(session):
    seed(session, PASSWORD, clinic_today())

    counts = count_rows(session)
    assert (counts["therapists"], counts["patients"], counts["rooms"]) == (6, 50, 4)
    assert counts["appointments"] == 100
    assert counts["exercises"] == len(seed_script.data.EXERCISES)
    roles = Counter(session.scalars(select(User.role)))
    assert roles == {"patient": 50, "therapist": 6, "receptionist": 1, "admin": 1}


def test_seed_can_run_twice_without_duplicates(session):
    seed(session, PASSWORD, clinic_today())
    before = count_rows(session)

    seed(session, PASSWORD, clinic_today())

    assert count_rows(session) == before


def test_seed_can_run_again_later(session):
    seed(session, PASSWORD, clinic_today())
    seed(session, PASSWORD, clinic_today() + timedelta(days=3))

    future = Counter(
        session.scalars(
            select(Appointment.patient_id).where(func.lower(Appointment.during) > datetime.now(UTC))
        )
    )
    assert max(future.values()) <= 3


@pytest.mark.parametrize("today", [date(2026, 11, 2), date(2027, 3, 15), date(2027, 7, 1)])
def test_appointments_fit_the_opening_hours(session, today):
    """Vérifié autour des changements d'heure de novembre et de mars."""
    seed(session, PASSWORD, today)
    rules = session.scalars(select(AvailabilityRule)).all()

    for appointment in session.scalars(select(Appointment)):
        start = appointment.during.lower.astimezone(CLINIC_TIMEZONE)
        end = appointment.during.upper.astimezone(CLINIC_TIMEZONE)
        assert any(
            rule.therapist_id == appointment.therapist_id
            and rule.weekday == start.isoweekday()
            and rule.start_time <= start.time()
            and end.time() <= rule.end_time
            for rule in rules
        )


def test_remote_database_needs_confirmation(monkeypatch):
    monkeypatch.setattr("sys.argv", ["seed"])
    monkeypatch.setattr(
        seed_script,
        "get_settings",
        lambda: type("S", (), {"database_url": "postgresql://u:secret@distant.example/db"}),
    )

    with pytest.raises(SystemExit) as error:
        seed_script.main()
    assert "distant.example" in str(error.value)
    assert "secret" not in str(error.value)


def test_short_password_is_refused(monkeypatch):
    monkeypatch.setattr("sys.argv", ["seed"])
    monkeypatch.setenv("SEED_PASSWORD", "court")

    with pytest.raises(SystemExit, match="12"):
        seed_script.main()
