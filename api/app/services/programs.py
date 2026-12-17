"""Programmes d'exercices attribués par le thérapeute (B-EXE-02).

Seulement à un patient qu'il suit ; chaque attribution et chaque lecture est journalisée.
"""

import uuid
from collections import defaultdict

from sqlalchemy import Row, func, select
from sqlalchemy.orm import Session

from app.core.encryption import decrypt, encrypt
from app.core.errors import AppError
from app.models import Exercise, Program, ProgramItem, Therapist
from app.schemas.programs import ProgramRequest
from app.services.audit import Actor, record_access
from app.services.care import check_care, get_therapist


class UnknownExerciseError(AppError):
    status_code = 422
    code = "unknown_exercise"
    message = "Exercice inconnu ou retiré de la bibliothèque"


def list_exercises(session: Session, limit: int, offset: int) -> tuple[list[Exercise], int]:
    """Bibliothèque des exercices proposés, par nom."""
    active = Exercise.is_active
    total = session.scalar(select(func.count()).select_from(Exercise).where(active))
    rows = session.scalars(
        select(Exercise)
        .where(active)
        .order_by(Exercise.name_fr, Exercise.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


def assign_program(
    session: Session, actor: Actor, patient_id: uuid.UUID, data: ProgramRequest
) -> Program:
    therapist = get_therapist(session, actor.user_id)
    check_care(session, actor, patient_id, "program.assign", record=False)
    wanted = [item.exercise_id for item in data.items]
    exercises = {
        exercise.id: exercise
        for exercise in session.scalars(
            select(Exercise).where(Exercise.id.in_(wanted), Exercise.is_active)
        )
    }
    if len(exercises) != len(wanted):
        raise UnknownExerciseError
    program = Program(
        # Connu avant l'écriture : le chiffrement des consignes est lié au programme.
        id=uuid.uuid4(),
        patient_id=patient_id,
        therapist_id=therapist.id,
        start_date=data.start_date,
        weeks=data.weeks,
    )
    seal_notes(program, data.notes)
    session.add(program)
    session.flush()
    session.add_all(
        ProgramItem(
            program_id=program.id,
            exercise_id=item.exercise_id,
            sets=item.sets or exercises[item.exercise_id].default_sets,
            reps=item.reps or exercises[item.exercise_id].default_reps,
            frequency=item.frequency,
            position=position,
        )
        for position, item in enumerate(data.items)
    )
    record_access(session, actor, "program.assign", patient_id, "program", program.id)
    session.commit()
    return program


def patient_programs(session: Session, actor: Actor, patient_id: uuid.UUID) -> list[Row]:
    """Programmes d'un patient suivi, le plus récent d'abord."""
    check_care(session, actor, patient_id, "program.list")
    rows = session.execute(
        select(Program, Therapist)
        .join(Therapist, Therapist.id == Program.therapist_id)
        .where(Program.patient_id == patient_id)
        .order_by(Program.created_at.desc(), Program.id)
    ).all()
    session.commit()
    return list(rows)


def program_items(session: Session, program_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Row]]:
    """Exercices de chaque programme, dans l'ordre choisi par le thérapeute."""
    grouped = defaultdict(list)
    rows = session.execute(
        select(ProgramItem, Exercise)
        .join(Exercise, Exercise.id == ProgramItem.exercise_id)
        .where(ProgramItem.program_id.in_(program_ids))
        .order_by(ProgramItem.position)
    )
    for item, exercise in rows:
        grouped[item.program_id].append((item, exercise))
    return grouped


def seal_notes(program: Program, notes: str | None) -> None:
    """Chiffre les consignes ; l'identifiant du programme doit déjà être connu."""
    program.notes_encrypted = encrypt(notes, notes_context(program)) if notes else None


def read_notes(program: Program) -> str | None:
    if program.notes_encrypted is None:
        return None
    return decrypt(program.notes_encrypted, notes_context(program))


def notes_context(program: Program) -> str:
    return f"programs.notes:{program.id}"
