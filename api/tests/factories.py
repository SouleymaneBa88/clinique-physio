"""Crée des données fictives pour les tests."""

from datetime import date

from app.models import Patient, Service, Therapist, User


def add(session, record):
    session.add(record)
    session.flush()
    return record


def add_user(session, email="anne@example.com", role="patient", **fields) -> User:
    return add(session, User(email=email, role=role, **fields))


def add_patient(session, user: User) -> Patient:
    return add(
        session,
        Patient(
            user_id=user.id,
            first_name="Anne",
            last_name="Fictive",
            date_of_birth=date(1990, 5, 17),
            phone="514-555-0100",
        ),
    )


def add_therapist(session, name="paul") -> Therapist:
    user = add_user(session, f"{name}@example.com", "therapist")
    return add(
        session,
        Therapist(
            user_id=user.id,
            first_name=name.capitalize(),
            last_name="Fictif",
            profession="physiotherapist",
            licence_number=f"FICTIF-{name}",
        ),
    )


def add_service(session, **fields) -> Service:
    values = {
        "name_fr": "Suivi",
        "name_en": "Follow-up",
        "description_fr": "Traitement de suivi",
        "description_en": "Follow-up treatment",
        "duration_min": 30,
        "price_cents": 9000,
        "deposit_cents": 2500,
    }
    return add(session, Service(**(values | fields)))
