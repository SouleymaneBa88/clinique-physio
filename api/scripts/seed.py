"""Remplit la base avec des données de démonstration fictives.

    SEED_PASSWORD=... python -m scripts.seed

Le script peut être relancé : il n'ajoute que ce qui manque.
"""

import argparse
import os
import sys
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from itertools import islice

from sqlalchemy import Table, func, make_url, select, update
from sqlalchemy.dialects.postgresql import Range, insert
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.passwords import hash_password
from app.models import (
    Appointment,
    AvailabilityRule,
    Consent,
    Exercise,
    Patient,
    Room,
    Service,
    Therapist,
    TherapistService,
    User,
)
from app.services.appointment_status import set_actor
from scripts import seed_data as data

MIN_PASSWORD_LENGTH = 12
LOCAL_HOSTS = ("127.0.0.1", "localhost", "db")
NAMESPACE = uuid.UUID("6a6c3a5e-3f0e-4a57-9d0c-5b1f0c7e2b11")


def stable_id(*parts: object) -> uuid.UUID:
    """Même identifiant à chaque exécution, pour ne jamais créer de doublon."""
    return uuid.uuid5(NAMESPACE, "/".join(str(part) for part in parts))


def add_missing(session: Session, model: type, rows: list[dict]) -> None:
    """Insère les lignes absentes et ignore celles qui existent déjà (ON CONFLICT DO NOTHING)."""
    if rows:
        table: Table = model.__table__
        session.execute(insert(table).values(rows).on_conflict_do_nothing())


def seed(session: Session, password: str, today: date) -> None:
    """Toutes les données de démonstration, dans l'ordre des dépendances."""
    seed_staff(session, password)
    seed_catalogue(session)
    seed_exercises(session)
    seed_patients(session, password)
    seed_appointments(session, today)


def user_row(email: str, role: str, password: str) -> dict:
    """Compte de démonstration, courriel déjà vérifié, avec un identifiant stable."""
    return {
        "id": stable_id("user", email),
        "email": email,
        "password_hash": hash_password(password),
        "role": role,
        "email_verified_at": datetime.now(UTC),
    }


def seed_staff(session: Session, password: str) -> None:
    """Le personnel devra configurer la MFA à sa première connexion."""
    users = [
        user_row("admin@example.com", "admin", password),
        user_row("accueil@example.com", "receptionist", password),
    ]
    therapists = []
    for n, (first_name, last_name, specialties, languages) in enumerate(data.THERAPISTS, start=1):
        user = user_row(f"therapeute{n}@example.com", "therapist", password)
        users.append(user)
        therapists.append(
            {
                "id": stable_id("therapist", n),
                "user_id": user["id"],
                "first_name": first_name,
                "last_name": last_name,
                "profession": "physiotherapist",
                "licence_number": f"FICTIF-{n:04}",
                "specialties": specialties,
                "languages": languages,
            }
        )
    add_missing(session, User, users)
    add_missing(session, Therapist, therapists)


def seed_catalogue(session: Session) -> None:
    """Services, salles et services offerts par chaque thérapeute."""
    therapist_ids = [stable_id("therapist", n) for n in range(1, len(data.THERAPISTS) + 1)]
    services = [{"id": stable_id("service", s["name_fr"]), **s} for s in data.SERVICES]
    add_missing(session, Service, services)
    add_missing(session, Room, [{"id": stable_id("room", r), "name": r} for r in data.ROOMS])
    add_missing(
        session,
        TherapistService,
        [{"therapist_id": t, "service_id": s["id"]} for t in therapist_ids for s in services],
    )
    add_missing(
        session,
        AvailabilityRule,
        [
            {
                "id": stable_id("rule", therapist_id, weekday, start),
                "therapist_id": therapist_id,
                "weekday": weekday,
                "start_time": start,
                "end_time": end,
            }
            for index, therapist_id in enumerate(therapist_ids)
            for weekday in range(1, 6)
            for start, end in (data.EARLY_HOURS if index % 2 == 0 else data.LATE_HOURS)
        ],
    )


def seed_exercises(session: Session) -> None:
    """Bibliothèque d'exercices fictive, en français et en anglais."""
    columns = (
        "name_fr",
        "name_en",
        "description_fr",
        "description_en",
        "instructions_fr",
        "instructions_en",
        "default_sets",
        "default_reps",
    )
    add_missing(
        session,
        Exercise,
        [
            {"id": stable_id("exercise", values[0]), **dict(zip(columns, values, strict=True))}
            for values in data.EXERCISES
        ],
    )


def seed_patients(session: Session, password: str) -> None:
    """50 patients fictifs, leurs comptes et leurs consentements."""
    users, patients, consents = [], [], []
    for n in range(1, data.PATIENT_COUNT + 1):
        user = user_row(f"patient{n:02}@example.com", "patient", password)
        users.append(user)
        patients.append(
            {
                "id": stable_id("patient", n),
                "user_id": user["id"],
                "first_name": data.FIRST_NAMES[(n - 1) % len(data.FIRST_NAMES)],
                "last_name": data.LAST_NAMES[(n - 1) // len(data.FIRST_NAMES)],
                "date_of_birth": date(1950, 1, 15) + timedelta(days=401 * n),
                # 555-0100 à 555-0199 : numéros réservés à la fiction.
                "phone": f"514-555-{99 + n:04}",
            }
        )
        for kind in ("privacy_policy", "electronic_communications"):
            consents.append(
                {
                    "id": stable_id("consent", n, kind),
                    "user_id": user["id"],
                    "type": kind,
                    "version": data.CONSENT_VERSION,
                }
            )
    add_missing(session, User, users)
    add_missing(session, Patient, patients)
    add_missing(session, Consent, consents)


def weekdays(start: date, step: int) -> Iterator[date]:
    """Jours ouvrables à partir de start, de step en step jours."""
    day = start
    while True:
        if day.isoweekday() <= 5:
            yield day
        day += timedelta(days=step)


def seed_appointments(session: Session, today: date) -> None:
    """Une évaluation passée et un suivi à venir par patient."""
    evaluation, follow_up = data.SERVICES[0], data.SERVICES[1]
    therapist_count = len(data.THERAPISTS)
    days_needed = -(-data.PATIENT_COUNT // therapist_count)
    past = list(islice(weekdays(today - timedelta(days=1), -1), days_needed))
    coming = list(islice(weekdays(today, 1), days_needed))
    has_future_visit = set(
        session.scalars(
            select(Appointment.patient_id).where(func.lower(Appointment.during) > func.now())
        )
    )

    appointments, past_visits = [], set()
    for index in range(data.PATIENT_COUNT):
        patient_id = stable_id("patient", index + 1)
        therapist, rank = index % therapist_count, index // therapist_count
        evaluated = appointment_row(
            stable_id("evaluation", patient_id), patient_id, therapist, evaluation, past[rank]
        )
        appointments.append(evaluated)
        past_visits.add(evaluated["id"])
        if patient_id not in has_future_visit:
            day = coming[rank]
            appointments.append(
                appointment_row(
                    stable_id("visit", patient_id, day), patient_id, therapist, follow_up, day
                )
            )

    # Tous créés confirmés par l'accueil ; PostgreSQL écrit l'historique (migration 0006).
    set_actor(session, stable_id("user", "accueil@example.com"))
    created = session.scalars(
        insert(Appointment).values(appointments).on_conflict_do_nothing().returning(Appointment.id)
    ).all()
    # Les visites passées suivent ensuite le parcours normal jusqu'à « completed ».
    done = [id_ for id_ in created if id_ in past_visits]
    for status in ("checked_in", "completed"):
        if done:
            session.execute(
                update(Appointment).where(Appointment.id.in_(done)).values(status=status)
            )


def appointment_row(
    id_: uuid.UUID, patient_id: uuid.UUID, therapist: int, service: dict, day: date
) -> dict:
    """Rendez-vous de démonstration à 9 h ou 10 h 30, dans une salle fixe par paire de
    thérapeutes.
    """
    # Trois thérapeutes à 9 h et trois à 10 h 30 : jamais plus de trois salles occupées.
    start = clinic_datetime(day, time(10, 30) if therapist % 2 else time(9))
    end = start.astimezone(UTC) + timedelta(minutes=service["duration_min"])
    return {
        "id": id_,
        "patient_id": patient_id,
        "therapist_id": stable_id("therapist", therapist + 1),
        "service_id": stable_id("service", service["name_fr"]),
        "room_id": stable_id("room", data.ROOMS[therapist // 2]),
        "during": Range(start.astimezone(UTC), end, bounds="[)"),
        "price_cents": service["price_cents"],
        "deposit_cents": service["deposit_cents"],
        "status": "confirmed",
        "created_by": stable_id("user", "accueil@example.com"),
    }


def main() -> None:
    """Point d'entrée : python -m scripts.seed [--remote]. Refuse une base distante sans
    --remote ; lit SEED_PASSWORD.
    """
    parser = argparse.ArgumentParser(description="Ajoute les données de démonstration.")
    parser.add_argument(
        "--remote", action="store_true", help="autorise une base qui n'est pas sur cette machine"
    )
    args = parser.parse_args()

    host = make_url(get_settings().database_url).host
    if host not in LOCAL_HOSTS and not args.remote:
        sys.exit(f"Base distante ({host}). Ajouter --remote pour confirmer.")
    password = os.environ.get("SEED_PASSWORD", "")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"SEED_PASSWORD doit contenir au moins {MIN_PASSWORD_LENGTH} caractères.")

    with Session(get_engine()) as session, session.begin():
        seed(session, password, clinic_today())
        counts = {
            model.__tablename__: session.scalar(select(func.count()).select_from(model))
            for model in (User, Therapist, Service, Room, Patient, Appointment, Exercise)
        }
    print(f"Base {host} prête :", ", ".join(f"{n} {name}" for name, n in counts.items()))


if __name__ == "__main__":
    main()
