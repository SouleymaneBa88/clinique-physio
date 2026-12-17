"""Bibliothèque d'exercices, programmes et séances (B-EXE-01, L2-15)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from cryptography.exceptions import InvalidTag
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.models import Exercise, ExerciseLog, Program, ProgramItem
from app.services.programs import read_notes, seal_notes
from scripts import seed_data
from tests.factories import add, add_patient, add_therapist, add_user


@pytest.fixture
def program(session):
    exercise = add(
        session,
        Exercise(
            name_fr="Pont fessier",
            name_en="Glute bridge",
            description_fr="d",
            description_en="d",
            instructions_fr="i",
            instructions_en="i",
            default_sets=3,
            default_reps=10,
        ),
    )
    program = Program(
        id=uuid.uuid4(),
        patient_id=add_patient(session, add_user(session)).id,
        therapist_id=add_therapist(session).id,
        start_date=date(2027, 1, 4),
        weeks=6,
    )
    seal_notes(program, "Éviter de forcer sur le genou droit.")
    add(session, program)
    item = add(
        session,
        ProgramItem(
            program_id=program.id, exercise_id=exercise.id, sets=3, reps=10, frequency=3, position=0
        ),
    )
    return program, item


def refused(session, record, constraint):
    with pytest.raises(IntegrityError, match=constraint):
        with session.begin_nested():
            add(session, record)


def test_library_is_complete_in_both_languages():
    names = [values[:2] for values in seed_data.EXERCISES]

    assert len(seed_data.EXERCISES) >= 10
    assert len({fr for fr, _ in names}) == len(names)
    for values in seed_data.EXERCISES:
        texts, (sets, reps) = values[:6], values[6:]
        assert all(text.strip() for text in texts)
        assert 1 <= sets <= 10 and 1 <= reps <= 100


def test_personal_notes_are_encrypted_and_bound_to_their_program(session, program):
    first, _ = program

    assert b"genou" not in first.notes_encrypted
    assert read_notes(first) == "Éviter de forcer sur le genou droit."
    other = Program(id=uuid.uuid4(), notes_encrypted=first.notes_encrypted)
    with pytest.raises(InvalidTag):
        read_notes(other)
    seal_notes(other, None)
    assert read_notes(other) is None


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"default_sets": 0}, "ck_exercises_default_sets"),
        ({"default_reps": 101}, "ck_exercises_default_reps"),
    ],
)
def test_exercise_doses_are_bounded(session, fields, constraint):
    values = {
        "name_fr": "x",
        "name_en": "x",
        "description_fr": "x",
        "description_en": "x",
        "instructions_fr": "x",
        "instructions_en": "x",
        "default_sets": 3,
        "default_reps": 10,
    }
    refused(session, Exercise(**(values | fields)), constraint)


@pytest.mark.parametrize("weeks", [0, 53])
def test_program_length_is_bounded(session, program, weeks):
    first, _ = program
    copy = Program(
        patient_id=first.patient_id,
        therapist_id=first.therapist_id,
        start_date=first.start_date,
        weeks=weeks,
    )
    refused(session, copy, "ck_programs_weeks")


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"sets": 11}, "ck_program_items_sets"),
        ({"reps": 0}, "ck_program_items_reps"),
        ({"frequency": 15}, "ck_program_items_frequency"),
        ({"position": -1}, "ck_program_items_position"),
        ({"position": 0}, "uq_program_items_program_id_position"),
    ],
)
def test_program_items_are_consistent(session, program, fields, constraint):
    first, item = program
    values = {
        "program_id": first.id,
        "exercise_id": item.exercise_id,
        "sets": 3,
        "reps": 10,
        "frequency": 3,
        "position": 1,
    }
    refused(session, ProgramItem(**(values | fields)), constraint)


@pytest.mark.parametrize("pain", [-1, 11])
def test_pain_level_goes_from_zero_to_ten(session, program, pain):
    _, item = program
    log = ExerciseLog(program_item_id=item.id, done_at=datetime.now(UTC), pain_level=pain)
    refused(session, log, "ck_exercise_logs_pain_level")


def test_same_session_sent_twice_is_recorded_once(session, program):
    """Le téléphone renvoie la séance si le réseau coupe : son identifiant évite le doublon."""
    _, item = program
    values = {"id": uuid.uuid4(), "program_item_id": item.id, "done_at": datetime.now(UTC)}
    for _ in range(2):
        session.execute(insert(ExerciseLog).values(values).on_conflict_do_nothing())

    assert session.scalar(select(func.count()).select_from(ExerciseLog)) == 1
