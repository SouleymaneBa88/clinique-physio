"""Défi B-D1 : 30 patients demandent la même plage au même instant."""

import asyncio
import threading
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, time, timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_datetime, clinic_today
from app.core.database import get_session
from app.core.tokens import new_access_token
from app.main import app
from app.models import Appointment, AuthSession, AvailabilityRule, TherapistService
from app.routers.appointments import HOLD_LIMIT
from tests.conftest import TEST_DATABASE_URL
from tests.factories import add, add_patient, add_service, add_therapist, add_user

PATIENTS = 30
START = clinic_datetime(clinic_today() + timedelta(days=7), time(10))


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
        # Une évaluation initiale : la règle RA-B-04 ne refuse aucun de ces nouveaux patients.
        service = add_service(session, is_initial_evaluation=True)
        add(session, TherapistService(therapist_id=therapist.id, service_id=service.id))
        for weekday in range(1, 8):
            add(
                session,
                AvailabilityRule(
                    therapist_id=therapist.id,
                    weekday=weekday,
                    start_time=time(9),
                    end_time=time(17),
                ),
            )
        headers = []
        for n in range(PATIENTS):
            user = add_user(session, f"patient{n}@example.com")
            add_patient(session, user)
            connection = add(
                session,
                AuthSession(
                    user_id=user.id,
                    client_app="mobile",
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                ),
            )
            headers.append({"Authorization": f"Bearer {new_access_token(user.id, connection.id)}"})
        ids = SimpleNamespace(therapist=therapist.id, service=service.id, headers=headers)
        session.commit()
    yield ids
    with Session(engine) as session:
        # Base de test seulement : le déclencheur du journal refuserait ce nettoyage.
        session.execute(text("SET LOCAL session_replication_role = replica"))
        session.execute(text("TRUNCATE users, services CASCADE"))
        session.commit()


@pytest.fixture
def booking_app(engine):
    """La vraie route, avec une session par demande et sans limite de débit."""
    all_ready = threading.Barrier(PATIENTS, timeout=20)

    def separate_session() -> Iterator[Session]:
        with Session(engine) as session:
            # Les 30 demandes partent ensemble vers la base.
            all_ready.wait()
            yield session

    app.dependency_overrides[get_session] = separate_session
    app.dependency_overrides[HOLD_LIMIT] = lambda: None
    yield app
    app.dependency_overrides.clear()


def send_all(app, clinic, starts) -> list[httpx.Response]:
    async def send() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://test") as http:
            return await asyncio.gather(
                *(
                    http.post(
                        "/api/v1/appointments/hold",
                        json={"service_id": str(clinic.service), "start": start.isoformat()},
                        headers=headers,
                    )
                    for headers, start in zip(clinic.headers, starts, strict=True)
                )
            )

    return asyncio.run(send())


def test_thirty_simultaneous_requests_give_one_appointment(engine, clinic, booking_app):
    responses = send_all(booking_app, clinic, [START] * PATIENTS)

    assert Counter(r.status_code for r in responses) == {201: 1, 409: PATIENTS - 1}
    refusals = [r.json()["detail"] for r in responses if r.status_code == 409]
    assert all(
        refusal == {"code": "slot_unavailable", "message": "Plage non disponible"}
        for refusal in refusals
    )
    with Session(engine) as session:
        assert len(session.scalars(select(Appointment)).all()) == 1


def test_preparation_margin_holds_under_pressure(engine, clinic, booking_app):
    """10 h et 10 h 30 ne se chevauchent pas : seule la marge de 5 min les sépare.

    La contrainte de la base ne voit pas la marge. Elle est vérifiée sous le verrou du
    thérapeute, sinon les deux plages seraient retenues ensemble.
    """
    starts = [START, START + timedelta(minutes=30)] * (PATIENTS // 2)

    responses = send_all(booking_app, clinic, starts)

    assert Counter(r.status_code for r in responses) == {201: 1, 409: PATIENTS - 1}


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
