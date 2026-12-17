"""Table des notes cliniques : chiffrement, immuabilité, aucune suppression (L2-10)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.exceptions import InvalidTag
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app.models import ClinicalNote
from app.schemas.clinical import SoapContent
from app.services.clinical_notes import read_content, seal
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

START = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)
SOAP = SoapContent(
    subjective="Douleur au genou droit depuis deux semaines.",
    objective="Flexion limitée à 110 degrés.",
    assessment="Syndrome fémoro-patellaire probable.",
    plan="Renforcement du quadriceps, revoir dans deux semaines.",
)


@pytest.fixture
def clinic(session):
    class Clinic:
        patient = add_patient(session, add_user(session))
        therapist = add_therapist(session)
        service = add_service(session)

        def visit(self, days=0):
            return add_appointment(
                session,
                patient=self.patient,
                therapist=self.therapist,
                service=self.service,
                start=START + timedelta(days=days),
                status="completed",
            )

        def note(self, appointment, content=SOAP, version=1, amends=None, signed=False):
            note = ClinicalNote(
                id=uuid.uuid4(),
                appointment_id=appointment.id,
                therapist_id=self.therapist.id,
                version=version,
                amends_note_id=amends.id if amends else None,
                signed_at=datetime.now(UTC) if signed else None,
            )
            seal(note, content)
            return add(session, note)

    return Clinic()


def refused(session, statement, error=ProgrammingError, match="note"):
    with pytest.raises(error, match=match):
        with session.begin_nested():
            session.execute(statement)


def test_content_is_encrypted_and_bound_to_its_note(session, clinic):
    note = clinic.note(clinic.visit())

    raw = session.scalar(select(ClinicalNote.content_encrypted).where(ClinicalNote.id == note.id))
    assert b"genou" not in raw
    assert read_content(note) == SOAP

    # Copié vers une autre note, le contenu devient illisible.
    other = clinic.note(clinic.visit(days=1))
    other.content_encrypted = note.content_encrypted
    with pytest.raises(InvalidTag):
        read_content(other)


@pytest.mark.parametrize(
    "statement",
    [delete(ClinicalNote), text("TRUNCATE clinical_notes"), text("TRUNCATE appointments CASCADE")],
    ids=["delete", "truncate", "truncate en cascade"],
)
def test_a_note_is_never_deleted(session, clinic, statement):
    clinic.note(clinic.visit(), signed=True)

    refused(session, statement, match="jamais supprimée")
    assert session.scalar(select(func.count()).select_from(ClinicalNote)) == 1


def test_draft_can_be_edited_then_signed(session, clinic):
    note = clinic.note(clinic.visit())

    seal(note, SOAP.model_copy(update={"plan": "Revoir dans une semaine."}))
    note.signed_at = datetime.now(UTC)
    session.flush()

    assert read_content(note).plan == "Revoir dans une semaine."


@pytest.mark.parametrize(
    "values",
    [
        {"content_encrypted": b"\x01autre"},
        {"signed_at": None},
        {"signed_at": datetime(2030, 1, 1, tzinfo=UTC)},
    ],
    ids=["contenu", "signature retirée", "signature changée"],
)
def test_signed_note_is_final(session, clinic, values):
    note = clinic.note(clinic.visit(), signed=True)

    refused(
        session,
        update(ClinicalNote).where(ClinicalNote.id == note.id).values(**values),
        match="signée ne change plus",
    )


@pytest.mark.parametrize(
    "column", ["appointment_id", "therapist_id", "version", "created_at"], ids=str
)
def test_identity_of_a_note_never_changes(session, clinic, column):
    note = clinic.note(clinic.visit())
    other = clinic.visit(days=1)
    values = {
        "appointment_id": other.id,
        "therapist_id": add_therapist(session, "lea").id,
        "version": 2,
        "created_at": datetime(2020, 1, 1, tzinfo=UTC),
    }

    refused(
        session,
        update(ClinicalNote).where(ClinicalNote.id == note.id).values({column: values[column]}),
        match="identité",
    )


def test_correction_is_an_addendum_on_the_same_appointment(session, clinic):
    visit = clinic.visit()
    original = clinic.note(visit, signed=True)

    addendum = clinic.note(
        visit, SOAP.model_copy(update={"objective": "Flexion à 115 degrés."}), 2, original
    )

    assert (addendum.version, addendum.amends_note_id) == (2, original.id)
    assert read_content(original) == SOAP


@pytest.mark.parametrize(
    ("version", "amends", "constraint"),
    [
        (1, "original", "ck_clinical_notes_amends_note_id"),
        (2, None, "ck_clinical_notes_amends_note_id"),
        (1, None, "uq_clinical_notes_appointment_id_version"),
        (0, "original", "ck_clinical_notes_version"),
    ],
    ids=["original qui corrige", "addenda sans note", "deux originales", "version 0"],
)
def test_versions_stay_consistent(session, clinic, version, amends, constraint):
    visit = clinic.visit()
    original = clinic.note(visit, signed=True)

    with pytest.raises(IntegrityError, match=constraint):
        with session.begin_nested():
            clinic.note(visit, version=version, amends=original if amends else None)


def test_addendum_cannot_point_to_another_appointment(session, clinic):
    original = clinic.note(clinic.visit(), signed=True)

    with pytest.raises(IntegrityError, match="fk_clinical_notes_amends_same_appointment"):
        with session.begin_nested():
            clinic.note(clinic.visit(days=1), version=2, amends=original)


def test_api_role_cannot_delete_a_note(session, clinic):
    clinic.note(clinic.visit())
    session.execute(text("SET LOCAL ROLE clinique_api"))

    refused(session, delete(ClinicalNote), match="permission denied")
