"""Programmes d'exercices attribués par le thérapeute (B-EXE-02).

Seulement à un patient qu'il suit ; chaque attribution et chaque lecture est journalisée.

Appelé par : /therapist/exercises et /therapist/patients/{id}/programs (thérapeute), /me/program et
/me/program/logs (patient). Côté web : web/src/pages/therapist/ProgramFormPage.jsx,
PatientRecordPage.jsx et AdherenceChart.jsx (thérapeute), web/src/pages/ProgramPage.jsx (patient).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Row, and_, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clinic_time import CLINIC_TIMEZONE, clinic_datetime, clinic_today
from app.core.encryption import decrypt, encrypt
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Exercise, ExerciseLog, Patient, Program, ProgramItem, Therapist
from app.schemas.programs import ProgramRequest, SessionLogRequest
from app.services.audit import Actor, record_access
from app.services.care import check_care, get_therapist
from app.services.schedule import NoPatientProfileError

# Une horloge de téléphone un peu en avance ne doit pas faire refuser la séance.
CLOCK_TOLERANCE = timedelta(minutes=5)


class NoProgramError(NotFoundError):
    code = "no_program"
    message = "Aucun programme en cours ni à venir"


class ProgramItemNotFoundError(NotFoundError):
    code = "program_item_not_found"
    message = "Exercice introuvable dans vos programmes"


class SessionLogNotFoundError(NotFoundError):
    code = "session_log_not_found"
    message = "Séance introuvable"


class SessionLogConflictError(ConflictError):
    code = "session_log_conflict"
    message = "Cet identifiant de séance est déjà utilisé"


class InvalidSessionTimeError(AppError):
    status_code = 422
    code = "invalid_session_time"
    message = "La séance doit dater de la période du programme, et pas du futur"


@dataclass(frozen=True)
class CurrentProgram:
    """Programme en cours du patient, son thérapeute, la semaine du programme et ses exercices
    avec les séances faites.
    """

    program: Program
    therapist: Therapist
    week: int
    # (exercice du programme, exercice, séances cette semaine, dernière séance)
    items: list[Row]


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
    """Crée un programme d'exercices pour un patient suivi par le thérapeute connecté.

    Les exercices doivent tous exister et être actifs ; les consignes sont chiffrées."""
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


def adherence(session: Session, programs: list[Program]) -> dict[uuid.UUID, list[dict]]:
    """Séances prévues et faites, semaine par semaine, pour chaque programme (B-EXE-04).

    Prévues : la somme des fréquences des exercices. Faites : les séances cochées, rangées
    dans la semaine du programme selon le jour à la clinique.
    """
    if not programs:
        return {}
    ids = [program.id for program in programs]
    planned = dict(
        session.execute(
            select(ProgramItem.program_id, func.sum(ProgramItem.frequency))
            .where(ProgramItem.program_id.in_(ids))
            .group_by(ProgramItem.program_id)
        ).all()
    )
    logs = defaultdict(list)
    for program_id, done_at, pain in session.execute(
        select(ProgramItem.program_id, ExerciseLog.done_at, ExerciseLog.pain_level)
        .join(ProgramItem, ProgramItem.id == ExerciseLog.program_item_id)
        .where(ProgramItem.program_id.in_(ids))
    ):
        logs[program_id].append((done_at.astimezone(CLINIC_TIMEZONE).date(), pain))

    result = {}
    for program in programs:
        done = [0] * program.weeks
        pains = [[] for _ in range(program.weeks)]
        for day, pain in logs[program.id]:
            week = (day - program.start_date).days // 7
            if 0 <= week < program.weeks:
                done[week] += 1
                if pain is not None:
                    pains[week].append(pain)
        result[program.id] = [
            {
                "week": week + 1,
                "start": program.start_date + timedelta(weeks=week),
                "planned": int(planned.get(program.id, 0)),
                "done": done[week],
                "pain_average": round(sum(pains[week]) / len(pains[week]), 1)
                if pains[week]
                else None,
            }
            for week in range(program.weeks)
        ]
    return result


def end_date(program: Program) -> date:
    """Dernier jour du programme, inclus."""
    return program.start_date + timedelta(weeks=program.weeks, days=-1)


def own_patient_id(session: Session, user_id: uuid.UUID) -> uuid.UUID:
    """Patient du jeton : jamais lu dans la requête."""
    patient_id = session.scalar(select(Patient.id).where(Patient.user_id == user_id))
    if patient_id is None:
        raise NoPatientProfileError
    return patient_id


def current_program(session: Session, user_id: uuid.UUID) -> CurrentProgram:
    """Programme en cours (le plus récent s'il y en a plusieurs), sinon le prochain."""
    patient_id = own_patient_id(session, user_id)
    today = clinic_today()
    rows = session.execute(
        select(Program, Therapist)
        .join(Therapist, Therapist.id == Program.therapist_id)
        .where(Program.patient_id == patient_id)
    ).all()
    running = [r for r in rows if r[0].start_date <= today <= end_date(r[0])]
    coming = [r for r in rows if r[0].start_date > today]
    if running:
        program, therapist = max(running, key=lambda r: (r[0].created_at, r[0].start_date))
    elif coming:
        program, therapist = min(coming, key=lambda r: r[0].start_date)
    else:
        raise NoProgramError

    started = program.start_date <= today
    week = (today - program.start_date).days // 7 + 1 if started else 0
    week_start = clinic_datetime(program.start_date + timedelta(weeks=max(week - 1, 0)), time())
    in_week = and_(ExerciseLog.program_item_id == ProgramItem.id, ExerciseLog.done_at >= week_start)
    done_this_week = select(func.count()).where(in_week).scalar_subquery()
    last_done = (
        select(func.max(ExerciseLog.done_at))
        .where(ExerciseLog.program_item_id == ProgramItem.id)
        .scalar_subquery()
    )
    items = session.execute(
        select(ProgramItem, Exercise, done_this_week, last_done)
        .join(Exercise, Exercise.id == ProgramItem.exercise_id)
        .where(ProgramItem.program_id == program.id)
        .order_by(ProgramItem.position)
    ).all()
    return CurrentProgram(program, therapist, week, list(items))


def log_session(
    session: Session, user_id: uuid.UUID, data: SessionLogRequest
) -> tuple[ExerciseLog, bool]:
    """Coche une séance. Renvoie la séance et True si elle vient d'être créée.

    Le même envoi répété (même identifiant, même exercice) rend la séance déjà notée.
    """
    patient_id = own_patient_id(session, user_id)
    program = session.scalar(
        select(Program)
        .join(ProgramItem, ProgramItem.program_id == Program.id)
        .where(ProgramItem.id == data.program_item_id, Program.patient_id == patient_id)
    )
    if program is None:
        raise ProgramItemNotFoundError
    now = datetime.now(UTC)
    done_at = data.done_at or now
    first = clinic_datetime(program.start_date, time())
    after_last = clinic_datetime(end_date(program) + timedelta(days=1), time())
    if not first <= done_at < after_last or done_at > now + CLOCK_TOLERANCE:
        raise InvalidSessionTimeError

    created = session.scalar(
        insert(ExerciseLog)
        .values(
            id=data.id,
            program_item_id=data.program_item_id,
            done_at=done_at,
            pain_level=data.pain_level,
        )
        .on_conflict_do_nothing()
        .returning(ExerciseLog.id)
    )
    log = session.get_one(ExerciseLog, data.id)
    if created is None and log.program_item_id != data.program_item_id:
        raise SessionLogConflictError
    session.commit()
    return log, created is not None


def remove_log(session: Session, user_id: uuid.UUID, log_id: uuid.UUID) -> None:
    """Décoche une de ses séances, cochée par erreur."""
    patient_id = own_patient_id(session, user_id)
    own_items = (
        select(ProgramItem.id)
        .join(Program, Program.id == ProgramItem.program_id)
        .where(Program.patient_id == patient_id)
    )
    removed = session.scalar(
        delete(ExerciseLog)
        .where(ExerciseLog.id == log_id, ExerciseLog.program_item_id.in_(own_items))
        .returning(ExerciseLog.id)
    )
    if removed is None:
        raise SessionLogNotFoundError
    session.commit()


def seal_notes(program: Program, notes: str | None) -> None:
    """Chiffre les consignes ; l'identifiant du programme doit déjà être connu."""
    program.notes_encrypted = encrypt(notes, notes_context(program)) if notes else None


def read_notes(program: Program) -> str | None:
    """Déchiffre les consignes du programme, s'il en a."""
    if program.notes_encrypted is None:
        return None
    return decrypt(program.notes_encrypted, notes_context(program))


def notes_context(program: Program) -> str:
    """Contexte de chiffrement des consignes du programme : les lie à ce programme précis."""
    return f"programs.notes:{program.id}"
