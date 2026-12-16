"""Défi B-D1 : 30 patients demandent la même plage au même instant."""

import asyncio
import threading
import uuid
from collections import Counter
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.orm import Session

from app.core.errors import register_error_handlers
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    Patient,
    Service,
    Therapist,
    User,
)
from app.services.booking import hold_slot
from tests.conftest import TEST_DATABASE_URL
from tests.factories import add_patient, add_service, add_therapist, add_user

PATIENTS = 30
START = datetime(2027, 3, 1, 15, 0, tzinfo=UTC)


@pytest.fixture
def engine():
    # Une connexion par patient, pour que les demandes se croisent vraiment dans la base.
    engine = create_engine(TEST_DATABASE_URL, pool_size=PATIENTS, max_overflow=0)
    yield engine
    engine.dispose()


@pytest.fixture
def clinic(engine):
    """Données enregistrées pour de vrai, car chaque demande a sa propre transaction."""
    with Session(engine) as session:
        therapist = add_therapist(session)
        service = add_service(session)
        patients = [
            add_patient(session, add_user(session, f"patient{n}@example.com"))
            for n in range(PATIENTS)
        ]
        ids = SimpleNamespace(
            therapist=therapist.id, service=service.id, patients=[p.id for p in patients]
        )
        session.commit()
    yield ids
    with Session(engine) as session:
        for model in (AppointmentStatusHistory, Appointment, Service, Patient, Therapist, User):
            session.execute(delete(model))
        session.commit()


def booking_app(engine, clinic) -> FastAPI:
    """Route d'essai : la vraie route, réservée aux patients connectés, arrive en L2."""
    app = FastAPI()
    register_error_handlers(app)
    all_ready = threading.Barrier(PATIENTS, timeout=20)

    @app.post("/hold/{patient_id}", status_code=201)
    def hold(patient_id: uuid.UUID) -> dict[str, str]:
        with Session(engine) as session:
            patient = session.get_one(Patient, patient_id)
            service = session.get_one(Service, clinic.service)
            all_ready.wait()
            appointment = hold_slot(
                session,
                patient_id=patient.id,
                therapist_id=clinic.therapist,
                service=service,
                start=START,
                created_by=patient.user_id,
            )
            return {"status": appointment.status}

    return app


def test_thirty_simultaneous_requests_give_one_appointment(engine, clinic):
    async def send_all() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=booking_app(engine, clinic))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            return await asyncio.gather(*(http.post(f"/hold/{id_}") for id_ in clinic.patients))

    responses = asyncio.run(send_all())

    assert Counter(r.status_code for r in responses) == {201: 1, 409: PATIENTS - 1}
    refusals = [r.json()["detail"] for r in responses if r.status_code == 409]
    assert all(
        refusal == {"code": "slot_unavailable", "message": "Plage non disponible"}
        for refusal in refusals
    )
    with Session(engine) as session:
        assert len(session.scalars(select(Appointment)).all()) == 1


def test_checking_before_inserting_is_not_enough(engine, clinic):
    """Montre le problème : sans contrainte, deux patients obtiennent la même plage."""
    slot = {"during": "[2027-03-01 15:00+00, 2027-03-01 15:30+00)"}
    with Session(engine) as session:
        session.execute(text("CREATE TABLE naive_appointments (during tstzrange)"))
        session.commit()
    try:
        with Session(engine) as first, Session(engine) as second:
            overlap = text(
                "SELECT count(*) FROM naive_appointments WHERE during && CAST(:during AS tstzrange)"
            )
            insert = text("INSERT INTO naive_appointments VALUES (CAST(:during AS tstzrange))")
            # Les deux vérifications passent avant la première insertion.
            assert first.scalar(overlap, slot) == 0
            assert second.scalar(overlap, slot) == 0
            first.execute(insert, slot)
            second.execute(insert, slot)
            first.commit()
            second.commit()
            assert first.scalar(overlap, slot) == 2
    finally:
        with Session(engine) as session:
            session.execute(text("DROP TABLE naive_appointments"))
            session.commit()
