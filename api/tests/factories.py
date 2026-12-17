"""Crée des données fictives pour les tests."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.dialects.postgresql import Range

from app.models import Appointment, Patient, Service, Therapist, User

# Chemin permis jusqu'à chaque état : PostgreSQL refuse de créer un rendez-vous déjà terminé.
PATHS = {
    "held": ["held"],
    "pending_payment": ["held", "pending_payment"],
    "expired": ["held", "expired"],
    "confirmed": ["confirmed"],
    "checked_in": ["confirmed", "checked_in"],
    "completed": ["confirmed", "checked_in", "completed"],
    "cancelled_by_patient": ["confirmed", "cancelled_by_patient"],
    "cancelled_by_clinic": ["confirmed", "cancelled_by_clinic"],
    "no_show": ["confirmed", "no_show"],
}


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


def add_appointment(
    session,
    *,
    patient: Patient,
    therapist: Therapist,
    service: Service,
    start: datetime,
    status: str = "confirmed",
    hold_expires_at: datetime | None = None,
    minutes: int | None = None,
    **fields,
) -> Appointment:
    """Rendez-vous amené à l'état voulu par les transitions permises."""
    first, *rest = PATHS[status]
    if first == "held" and hold_expires_at is None:
        hold_expires_at = datetime.now(UTC) + timedelta(minutes=10)
    end = start + timedelta(minutes=minutes or service.duration_min)
    values = {
        "patient_id": patient.id,
        "therapist_id": therapist.id,
        "service_id": service.id,
        "during": Range(start, end, bounds="[)"),
        "status": first,
        "hold_expires_at": hold_expires_at,
        "price_cents": service.price_cents,
        "deposit_cents": service.deposit_cents,
        "created_by": patient.user_id,
    }
    appointment = add(session, Appointment(**(values | fields)))
    for step in rest:
        appointment.status = step
        session.flush()
    return appointment
