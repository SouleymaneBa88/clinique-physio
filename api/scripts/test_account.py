"""Crée un patient de test complet sur la base locale, pour essayer le site et l'application.

    python -m scripts.test_account

Le compte est vérifié et possède un rendez-vous passé, deux à venir (confirmés : le patient
ne voit pas les autres) et un programme d'exercices. Le mot de passe vient de
TEST_ACCOUNT_PASSWORD, obligatoire : le script ne l'affiche jamais. Refuse toute base qui
n'est pas sur cette machine. Relancé, il remet le mot de passe et complète le reste.
"""

import os
import sys
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import make_url, select, update
from sqlalchemy.dialects.postgresql import Range, insert
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.passwords import hash_password
from app.models import Appointment, Consent, ExerciseLog, Patient, Program, ProgramItem, User
from app.services.appointment_status import set_actor
from scripts import seed_data as data
from scripts.seed import LOCAL_HOSTS, MIN_PASSWORD_LENGTH, add_missing, seed_exercises, stable_id

EMAIL = "patient.test@example.com"
THERAPIST = 1
ROOM = "Salle 4"


def next_weekday(day: date, step: int = 1) -> date:
    """Prochain jour ouvrable dans la direction donnée (step = 1 vers l'avant, -1 vers
    l'arrière).
    """
    day += timedelta(days=step)
    while day.isoweekday() > 5:
        day += timedelta(days=step)
    return day


def appointment(key: str, patient_id, service: dict, day: date, hour: time, status: str) -> dict:
    """Rendez-vous du patient de test avec le thérapeute et la salle fixés."""
    start = clinic_datetime(day, hour).astimezone(UTC)
    return {
        "id": stable_id("test-account", key),
        "patient_id": patient_id,
        "therapist_id": stable_id("therapist", THERAPIST),
        "service_id": stable_id("service", service["name_fr"]),
        "room_id": stable_id("room", ROOM),
        "during": Range(start, start + timedelta(minutes=service["duration_min"]), bounds="[)"),
        "price_cents": service["price_cents"],
        "deposit_cents": service["deposit_cents"],
        "status": status,
        "created_by": stable_id("user", "accueil@example.com"),
    }


def create(session: Session, password: str, today: date) -> None:
    """Crée ou complète le compte de test : patient vérifié, rendez-vous passés et à venir,
    programme d'exercices.
    """
    user_id, patient_id = stable_id("user", EMAIL), stable_id("test-account", "patient")
    add_missing(
        session,
        User,
        [
            {
                "id": user_id,
                "email": EMAIL,
                "password_hash": hash_password(password),
                "role": "patient",
                "email_verified_at": datetime.now(UTC),
            }
        ],
    )
    # Relancé, le script remet le mot de passe et lève un éventuel verrouillage.
    session.execute(
        update(User)
        .where(User.id == user_id)
        .values(password_hash=hash_password(password), failed_login_count=0, locked_until=None)
    )
    add_missing(
        session,
        Patient,
        [
            {
                "id": patient_id,
                "user_id": user_id,
                "first_name": "Maude",
                "last_name": "Lavoie",
                "date_of_birth": date(1991, 4, 12),
                "phone": "514-555-0198",
            }
        ],
    )
    add_missing(
        session,
        Consent,
        [
            {
                "id": stable_id("test-account", kind),
                "user_id": user_id,
                "type": kind,
                "version": data.CONSENT_VERSION,
            }
            for kind in ("privacy_policy", "electronic_communications")
        ],
    )

    evaluation, follow_up = data.SERVICES[0], data.SERVICES[1]
    set_actor(session, stable_id("user", "accueil@example.com"))
    past = appointment(
        "evaluation", patient_id, evaluation, next_weekday(today, -1), time(15), "confirmed"
    )
    coming = [
        appointment("next", patient_id, follow_up, next_weekday(today), time(15), "confirmed"),
        appointment(
            "following",
            patient_id,
            follow_up,
            next_weekday(today + timedelta(days=14)),
            time(15),
            "confirmed",
        ),
    ]
    created = session.scalars(
        insert(Appointment)
        .values([past, *coming])
        .on_conflict_do_nothing()
        .returning(Appointment.id)
    ).all()
    if past["id"] in created:
        for status in ("checked_in", "completed"):
            session.execute(
                update(Appointment).where(Appointment.id == past["id"]).values(status=status)
            )
    # Une base semée avant l'arrivée des exercices n'en a pas encore.
    seed_exercises(session)
    program_id = stable_id("test-account", "program")
    add_missing(
        session,
        Program,
        [
            {
                "id": program_id,
                "patient_id": patient_id,
                "therapist_id": stable_id("therapist", THERAPIST),
                "start_date": today - timedelta(days=7),
                "weeks": 4,
            }
        ],
    )
    items = [
        {
            "id": stable_id("test-account", "item", position),
            "program_id": program_id,
            "exercise_id": stable_id("exercise", values[0]),
            "sets": values[6],
            "reps": values[7],
            "frequency": 5,
            "position": position,
        }
        for position, values in enumerate(data.EXERCISES[:3])
    ]
    add_missing(session, ProgramItem, items)
    already = session.scalar(
        select(ExerciseLog.id).where(ExerciseLog.program_item_id == items[0]["id"]).limit(1)
    )
    if already is None:
        add_missing(
            session,
            ExerciseLog,
            [
                {
                    "id": stable_id("test-account", "log"),
                    "program_item_id": items[0]["id"],
                    "done_at": datetime.now(UTC),
                    "pain_level": 2,
                }
            ],
        )


def main() -> None:
    """Point d'entrée : python -m scripts.test_account. Base locale seulement ; lit
    TEST_ACCOUNT_PASSWORD.
    """
    host = make_url(get_settings().database_url).host
    if host not in LOCAL_HOSTS:
        sys.exit(f"Base distante ({host}) : ce compte de test est réservé à la base locale.")
    password = os.environ.get("TEST_ACCOUNT_PASSWORD", "")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Donnez TEST_ACCOUNT_PASSWORD ({MIN_PASSWORD_LENGTH} caractères au moins).")

    with Session(get_engine()) as session, session.begin():
        create(session, password, clinic_today())

    print(f"Compte de test prêt sur {host} : {EMAIL}")


if __name__ == "__main__":
    main()
