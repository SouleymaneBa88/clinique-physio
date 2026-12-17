"""Vérifie les droits du rôle PostgreSQL utilisé par l'API en ligne."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.exc import ProgrammingError

from app.core.config import Settings
from app.core.database import Base
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    AuditLog,
    ClinicalNote,
    Exercise,
    Patient,
    Program,
    User,
)
from app.services.booking import hold_slot
from tests.factories import add, add_patient, add_service, add_therapist, add_user


@pytest.fixture
def api_session(session):
    session.execute(text("SET LOCAL ROLE clinique_api"))
    return session


def test_every_table_is_usable_by_the_api(session):
    """Rappelle d'accorder les droits quand une migration ajoute une table."""
    can_use = text("SELECT has_table_privilege('clinique_api', :table, :privilege)")
    for privilege in ("SELECT", "INSERT"):
        missing = [
            table
            for table in Base.metadata.tables
            if not session.scalar(can_use, {"table": table, "privilege": privilege})
        ]
        assert missing == []


def test_api_can_book_a_slot(api_session):
    patient = add_patient(api_session, add_user(api_session))
    therapist = add_therapist(api_session)

    appointment = hold_slot(
        api_session,
        patient_id=patient.id,
        therapist_id=therapist.id,
        service=add_service(api_session),
        start=datetime(2027, 3, 1, 15, 0, tzinfo=UTC),
        created_by=patient.user_id,
    )

    assert appointment.status == "held"


def test_api_can_add_an_audit_line(api_session):
    line = add(api_session, AuditLog(action="patient.read"))

    assert line.id is not None


@pytest.mark.parametrize(
    "statement",
    [
        update(AuditLog).values(action="efface"),
        delete(AuditLog),
        update(AppointmentStatusHistory).values(to_status="held"),
        delete(AppointmentStatusHistory),
        delete(Appointment),
        delete(ClinicalNote),
        delete(Exercise),
        delete(Program),
        text("ALTER TABLE clinical_notes DISABLE TRIGGER clinical_notes_signed_are_final"),
        delete(Patient),
        delete(User),
        text("ALTER TABLE audit_logs DISABLE TRIGGER audit_logs_append_only"),
        text("ALTER TABLE appointments DISABLE TRIGGER appointments_follow_status"),
        text("DROP FUNCTION follow_appointment_status() CASCADE"),
        text("DROP TABLE audit_logs"),
        text("CREATE TABLE intruse (id int)"),
        text("SELECT * FROM alembic_version"),
    ],
    ids=str,
)
def test_api_cannot_rewrite_history_or_change_the_schema(api_session, statement):
    with pytest.raises(ProgrammingError, match="permission denied|must be owner"):
        api_session.execute(statement)


def test_migrations_may_use_another_account():
    settings = Settings(
        database_url="postgresql://api:p@host/db",
        migration_database_url="postgresql://owner:p@host/db",
    )

    assert settings.migration_database_url == "postgresql+psycopg://owner:p@host/db"
