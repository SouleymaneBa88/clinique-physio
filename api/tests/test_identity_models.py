from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app.models import AuditLog, CareAssignment, User
from tests.factories import add_patient, add_therapist, add_user


def test_new_user_has_safe_defaults(session):
    user = add_user(session)

    assert user.language == "fr"
    assert user.is_active is True
    assert user.failed_login_count == 0
    assert user.email_verified_at is None
    assert user.created_at.tzinfo is not None


def test_email_is_unique_whatever_the_case(session):
    add_user(session, "anne@example.com")

    with pytest.raises(IntegrityError, match="uq_users_email_lower"):
        add_user(session, "Anne@Example.com")


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"role": "superadmin"}, "ck_users_role"),
        ({"language": "es"}, "ck_users_language"),
        ({"mfa_enabled_at": datetime(2026, 1, 1, tzinfo=UTC)}, "ck_users_mfa_secret"),
    ],
)
def test_invalid_user_is_refused(session, fields, constraint):
    with pytest.raises(IntegrityError, match=constraint):
        add_user(session, **fields)


def test_user_with_a_patient_record_cannot_be_deleted(session):
    user = add_user(session)
    add_patient(session, user)

    with pytest.raises(IntegrityError, match="fk_patients_user_id"):
        session.execute(delete(User).where(User.id == user.id))


def test_patient_is_assigned_once_to_a_therapist(session):
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session)
    keys = {"therapist_id": therapist.id, "patient_id": patient.id}
    assigned_by = therapist.user_id
    session.add(CareAssignment(**keys, assigned_by=assigned_by))
    session.flush()
    session.expunge_all()

    session.add(CareAssignment(**keys, assigned_by=assigned_by))
    with pytest.raises(IntegrityError, match="pk_care_assignments"):
        session.flush()


@pytest.mark.parametrize(
    "statement",
    [update(AuditLog).values(action="efface"), delete(AuditLog), text("TRUNCATE audit_logs")],
    ids=["update", "delete", "truncate"],
)
def test_audit_log_is_append_only(session, statement):
    user = add_user(session)
    session.add(AuditLog(actor_id=user.id, action="patient.read", ip="192.0.2.1"))
    session.flush()

    with pytest.raises(ProgrammingError, match="seulement des ajouts"):
        session.execute(statement)
