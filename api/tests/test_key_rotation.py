import base64
import uuid
from datetime import UTC, datetime

import pytest
from cryptography.exceptions import InvalidTag
from pydantic import ValidationError
from sqlalchemy import LargeBinary, select

from app.core.config import Settings, get_settings
from app.core.database import Base
from app.core.encryption import decrypt, encrypt, reencrypt
from app.models import AuditLog, ClinicalNote
from app.schemas.auth import EmergencyContact
from app.schemas.clinical import SoapContent
from app.services.clinical_notes import read_content, seal
from app.services.patients import encrypt_emergency_contact, read_emergency_contact
from scripts.rotate_encryption_key import FIELDS, rotate
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

OLD = base64.b64encode(bytes(32)).decode()
NEW = base64.b64encode(bytes(range(32))).decode()
OTHER = base64.b64encode(bytes([7] * 32)).decode()


@pytest.fixture
def keys(monkeypatch):
    """Change les clés lues par l'API, puis remet celles des autres tests."""

    def use(current, previous=None):
        monkeypatch.setenv("ENCRYPTION_KEY", current)
        if previous:
            monkeypatch.setenv("ENCRYPTION_KEY_PREVIOUS", previous)
        else:
            monkeypatch.delenv("ENCRYPTION_KEY_PREVIOUS", raising=False)
        get_settings.cache_clear()

    yield use
    monkeypatch.undo()
    get_settings.cache_clear()


def test_the_previous_key_is_still_read_during_a_rotation(keys):
    keys(OLD)
    value = encrypt("secret", "users.mfa_secret:1")

    keys(NEW, previous=OLD)

    assert decrypt(value, "users.mfa_secret:1") == "secret"


def test_new_values_use_the_new_key(keys):
    keys(NEW, previous=OLD)
    value = encrypt("secret", "ctx")

    keys(NEW)

    assert decrypt(value, "ctx") == "secret"


def test_without_the_previous_key_old_values_are_unreadable(keys):
    keys(OLD)
    value = encrypt("secret", "ctx")

    keys(NEW)

    with pytest.raises(InvalidTag):
        decrypt(value, "ctx")


def test_reencrypt_leaves_current_values_alone(keys):
    keys(NEW, previous=OLD)

    assert reencrypt(encrypt("secret", "ctx"), "ctx") is None


def test_reencrypt_refuses_an_unknown_key(keys):
    keys(OTHER)
    value = encrypt("secret", "ctx")
    keys(NEW, previous=OLD)

    with pytest.raises(InvalidTag):
        reencrypt(value, "ctx")


def test_rotation_rewrites_every_field_then_the_old_key_can_go(session, keys):
    keys(OLD)
    user = add_user(session, email="soignant@example.com", role="therapist")
    user.mfa_secret_encrypted = encrypt("JBSWY3DPEHPK3PXP", f"users.mfa_secret:{user.id}")
    patient = add_patient(session, add_user(session))
    contact = EmergencyContact(name="Léa Exemple", phone="514-555-0199")
    patient.emergency_contact_encrypted = encrypt_emergency_contact(patient, contact)
    session.flush()

    keys(NEW, previous=OLD)
    first = rotate(session)
    second = rotate(session, write=False)

    assert first.rewritten >= 2 and not first.unreadable
    assert second.rewritten == 0
    keys(NEW)
    assert decrypt(user.mfa_secret_encrypted, f"users.mfa_secret:{user.id}") == "JBSWY3DPEHPK3PXP"
    assert read_emergency_contact(patient) == contact
    assert session.scalar(select(AuditLog).where(AuditLog.action == "encryption.key_rotated"))


def test_rotation_rewrites_signed_clinical_notes(session, keys):
    """Une note signée ne change plus, sauf pour ce rechiffrement au contenu identique."""
    keys(OLD)
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session)
    appointment = add_appointment(
        session,
        patient=patient,
        therapist=therapist,
        service=add_service(session),
        start=datetime(2026, 11, 2, 15, tzinfo=UTC),
        status="completed",
    )
    note = ClinicalNote(
        id=uuid.uuid4(),
        appointment_id=appointment.id,
        therapist_id=therapist.id,
        signed_at=datetime.now(UTC),
    )
    content = SoapContent(subjective="S", objective="O", assessment="A", plan="P")
    seal(note, content)
    add(session, note)
    before = note.content_encrypted

    keys(NEW, previous=OLD)
    report = rotate(session)

    assert not report.unreadable
    session.refresh(note)
    assert note.content_encrypted != before
    keys(NEW)
    assert read_content(note) == content


def test_check_mode_writes_nothing(session, keys):
    keys(OLD)
    user = add_user(session, role="therapist")
    before = encrypt("secret", f"users.mfa_secret:{user.id}")
    user.mfa_secret_encrypted = before
    # Enregistré comme en vrai : le mode --check annule sa propre transaction.
    session.commit()

    keys(NEW, previous=OLD)
    report = rotate(session, write=False)

    assert report.rewritten >= 1
    session.refresh(user)
    assert user.mfa_secret_encrypted == before


def test_unreadable_values_are_reported_without_their_content(session, keys):
    keys(OTHER)
    user = add_user(session, role="therapist")
    user.mfa_secret_encrypted = encrypt("secret", f"users.mfa_secret:{user.id}")
    session.flush()

    keys(NEW, previous=OLD)
    report = rotate(session, write=False)

    assert f"users.mfa_secret_encrypted:{user.id}" in report.unreadable
    assert not any("secret" in item.split(":")[0].split(".")[0] for item in report.unreadable)


def test_every_encrypted_column_is_covered_by_the_rotation():
    """Une colonne chiffrée oubliée deviendrait illisible après la rotation."""
    encrypted = {
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, LargeBinary) or column.name.endswith("_encrypted")
    }
    covered = {f"{item.model.__tablename__}.{item.column}" for item in FIELDS}

    assert encrypted == covered


@pytest.mark.parametrize(
    ("current", "previous", "message"),
    [(None, OLD, "exige une nouvelle"), (OLD, OLD, "doit différer")],
)
def test_a_previous_key_needs_a_different_current_key(monkeypatch, current, previous, message):
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    with pytest.raises(ValidationError, match=message):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://x:x@127.0.0.1/x",
            encryption_key=current,
            encryption_key_previous=previous,
        )
