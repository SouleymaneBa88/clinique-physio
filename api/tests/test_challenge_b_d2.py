"""Défi B-D2 : heures stockées en UTC, affichées à Montréal (B-BKG-07, RA-B-09).

Ce fichier prouve l'affichage. Les plages sont prouvées dans `test_slots.py`, la règle des
24 h dans `test_patient_changes_api.py` : voir `docs/challenges.md`.
"""

from datetime import UTC, date, datetime, time

import pytest

from app.core.clinic_time import clinic_datetime
from app.models import User
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user


@pytest.fixture
def book(session, connect):
    """Rendez-vous de 10 h, heure de Montréal, lu ensuite par la patiente."""
    patient = add_patient(session, add_user(session))
    therapist = add_therapist(session, "lea")
    service = add_service(session, duration_min=30)
    headers = connect(session.get(User, patient.user_id))

    def create(day):
        appointment = add_appointment(
            session,
            patient=patient,
            therapist=therapist,
            service=service,
            start=clinic_datetime(day, time(10)),
        )
        return appointment, headers

    return create


@pytest.mark.parametrize(
    ("day", "stored", "shown"),
    [
        # Lundi avant le changement de novembre : heure avancée, UTC−4.
        (date(2027, 11, 1), datetime(2027, 11, 1, 14, tzinfo=UTC), "2027-11-01T10:00:00-04:00"),
        # Critère du cahier : lundi après le changement de novembre, UTC−5.
        (date(2027, 11, 8), datetime(2027, 11, 8, 15, tzinfo=UTC), "2027-11-08T10:00:00-05:00"),
        # Lundi après le changement de mars, de retour à UTC−4.
        (date(2027, 3, 15), datetime(2027, 3, 15, 14, tzinfo=UTC), "2027-03-15T10:00:00-04:00"),
    ],
)
def test_ten_oclock_stays_ten_oclock(api, session, book, day, stored, shown):
    appointment, headers = book(day)
    session.refresh(appointment)

    # La base garde l'instant exact : son heure UTC change avec le décalage...
    assert appointment.during.lower == stored
    # ...et l'API le rend à l'heure de Montréal, avec son décalage du jour.
    response = api.get(f"/api/v1/me/appointments/{appointment.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["start"] == shown
