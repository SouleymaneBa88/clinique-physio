"""Le patient suit son programme : séance cochée, douleur de 0 à 10 (B-EXE-03, L2-17)."""

import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import func, select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import Exercise, ExerciseLog, Program, ProgramItem, User
from app.services.programs import seal_notes
from tests.factories import add, add_patient, add_therapist, add_user

API = "/api/v1/me/program"
TODAY = clinic_today()


def exercise(session, name):
    return add(
        session,
        Exercise(
            name_fr=name,
            name_en=f"{name} (EN)",
            description_fr="Description",
            description_en="Description (EN)",
            instructions_fr="Consignes",
            instructions_en="Instructions",
            default_sets=3,
            default_reps=10,
        ),
    )


@pytest.fixture
def clinic(session, connect):
    """Anne a un programme de Paul (pont, puis squat). Bob a le sien."""

    class Clinic:
        anne = add_patient(session, add_user(session))
        bob = add_patient(session, add_user(session, "bob@example.com"))
        paul = add_therapist(session, "paul")
        bridge = exercise(session, "Pont fessier")
        squat = exercise(session, "Squat contre le mur")

        def program(self, patient, start=TODAY, weeks=4, notes=None, created_at=None):
            program = Program(
                id=uuid.uuid4(),
                patient_id=patient.id,
                therapist_id=self.paul.id,
                start_date=start,
                weeks=weeks,
            )
            seal_notes(program, notes)
            if created_at:
                program.created_at = created_at
            add(session, program)
            items = [
                add(
                    session,
                    ProgramItem(
                        program_id=program.id,
                        exercise_id=ex.id,
                        sets=3,
                        reps=10,
                        frequency=frequency,
                        position=position,
                    ),
                )
                for position, (ex, frequency) in enumerate([(self.bridge, 5), (self.squat, 3)])
            ]
            return program, items

        def headers(self, patient):
            return connect(session.get_one(User, patient.user_id))

    return Clinic()


@pytest.fixture
def anne(clinic):
    program, items = clinic.program(clinic.anne, TODAY - timedelta(days=9), notes="Doucement.")
    return program, items


def send(api, clinic, item, patient=None, log_id=None, **fields):
    body = {"id": str(log_id or uuid.uuid4()), "program_item_id": str(item.id)} | fields
    return api.post(f"{API}/logs", json=body, headers=clinic.headers(patient or clinic.anne))


def count(session):
    return session.scalar(select(func.count()).select_from(ExerciseLog))


def test_patient_reads_current_program(api, clinic, anne):
    program, items = anne
    clinic.program(clinic.bob)

    response = api.get(API, headers=clinic.headers(clinic.anne))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(program.id)
    assert body["therapist_name"] == "Paul Fictif"
    assert body["week"] == 2
    assert body["start_date"] == str(TODAY - timedelta(days=9))
    assert body["end_date"] == str(TODAY - timedelta(days=9) + timedelta(days=27))
    assert body["notes"] == "Doucement."
    assert [i["id"] for i in body["items"]] == [str(i.id) for i in items]
    first = body["items"][0]
    assert first["name_fr"] == "Pont fessier"
    assert first["instructions_en"] == "Instructions"
    assert first["frequency"] == 5
    assert first["done_this_week"] == 0
    assert first["last_done_at"] is None


def test_sessions_count_only_for_the_current_week(api, session, clinic, anne):
    _, (bridge, squat) = anne
    week_start = clinic_datetime(TODAY - timedelta(days=2), time())
    for done_at in (week_start - timedelta(hours=1), week_start, week_start + timedelta(hours=5)):
        add(session, ExerciseLog(program_item_id=bridge.id, done_at=done_at, pain_level=3))

    items = api.get(API, headers=clinic.headers(clinic.anne)).json()["items"]

    assert items[0]["done_this_week"] == 2
    assert datetime.fromisoformat(items[0]["last_done_at"]) == week_start + timedelta(hours=5)
    assert items[1]["done_this_week"] == 0


def test_upcoming_program_is_shown_before_it_starts(api, clinic):
    later, _ = clinic.program(clinic.anne, TODAY + timedelta(days=20))
    soon, _ = clinic.program(clinic.anne, TODAY + timedelta(days=3))
    clinic.program(clinic.anne, TODAY - timedelta(weeks=8), weeks=2)

    body = api.get(API, headers=clinic.headers(clinic.anne)).json()

    assert body["id"] == str(soon.id)
    assert body["week"] == 0


def test_newest_running_program_wins(api, clinic):
    yesterday = datetime.now(UTC) - timedelta(days=1)
    clinic.program(clinic.anne, TODAY - timedelta(days=14), weeks=6, created_at=yesterday)
    newest, _ = clinic.program(clinic.anne, TODAY)

    body = api.get(API, headers=clinic.headers(clinic.anne)).json()

    assert body["id"] == str(newest.id)
    assert body["week"] == 1


def test_running_program_beats_an_upcoming_one(api, clinic, anne):
    clinic.program(clinic.anne, TODAY + timedelta(days=3))

    assert api.get(API, headers=clinic.headers(clinic.anne)).json()["id"] == str(anne[0].id)


def test_last_day_still_counts(api, clinic):
    program, _ = clinic.program(clinic.anne, TODAY - timedelta(days=13), weeks=2)

    body = api.get(API, headers=clinic.headers(clinic.anne)).json()

    assert body["id"] == str(program.id)
    assert body["week"] == 2


@pytest.mark.parametrize("start", [None, TODAY - timedelta(days=14)])
def test_no_program(api, clinic, start):
    if start:
        clinic.program(clinic.anne, start, weeks=2)

    response = api.get(API, headers=clinic.headers(clinic.anne))

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "no_program"


def test_patient_without_profile_is_refused(api, session, connect):
    user = add_user(session, "sans-dossier@example.com")

    assert api.get(API, headers=connect(user)).status_code == 403


def test_patient_checks_a_session(api, session, clinic, anne):
    _, (bridge, _) = anne
    log_id = uuid.uuid4()

    response = send(api, clinic, bridge, log_id=log_id, pain_level=4)

    assert response.status_code == 201
    assert response.json()["id"] == str(log_id)
    assert response.json()["pain_level"] == 4
    log = session.get_one(ExerciseLog, log_id)
    assert log.program_item_id == bridge.id
    assert abs(log.done_at - datetime.now(UTC)) < timedelta(minutes=1)
    items = api.get(API, headers=clinic.headers(clinic.anne)).json()["items"]
    assert items[0]["done_this_week"] == 1


def test_same_session_sent_twice_is_stored_once(api, session, clinic, anne):
    _, (bridge, _) = anne
    log_id = uuid.uuid4()
    done_at = datetime.now(UTC) - timedelta(hours=2)

    first = send(api, clinic, bridge, log_id=log_id, done_at=done_at.isoformat(), pain_level=2)
    again = send(api, clinic, bridge, log_id=log_id, done_at=done_at.isoformat(), pain_level=2)

    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json() == first.json()
    assert count(session) == 1


def test_reused_id_on_another_exercise_is_refused(api, session, clinic, anne):
    _, (bridge, squat) = anne
    log_id = uuid.uuid4()
    send(api, clinic, bridge, log_id=log_id)

    response = send(api, clinic, squat, log_id=log_id)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "session_log_conflict"
    assert count(session) == 1


def test_reused_id_from_another_patient_is_refused(api, session, clinic, anne):
    _, (bridge, _) = anne
    _, (bob_bridge, _) = clinic.program(clinic.bob)
    log_id = uuid.uuid4()
    send(api, clinic, bridge, log_id=log_id)

    response = send(api, clinic, bob_bridge, clinic.bob, log_id=log_id)

    assert response.status_code == 409
    assert session.get_one(ExerciseLog, log_id).program_item_id == bridge.id


def test_cannot_check_another_patients_exercise(api, session, clinic, anne):
    _, (bob_bridge, _) = clinic.program(clinic.bob)

    for item_id in (bob_bridge.id, uuid.uuid4()):
        response = api.post(
            f"{API}/logs",
            json={"id": str(uuid.uuid4()), "program_item_id": str(item_id)},
            headers=clinic.headers(clinic.anne),
        )
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "program_item_not_found"
    assert count(session) == 0


@pytest.mark.parametrize(
    "done_at",
    [
        datetime.now(UTC) + timedelta(hours=1),
        clinic_datetime(TODAY - timedelta(days=10), time(12)),
    ],
    ids=["futur", "avant-le-debut"],
)
def test_session_time_must_be_in_the_program(api, session, clinic, anne, done_at):
    response = send(api, clinic, anne[1][0], done_at=done_at.isoformat())

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_session_time"
    assert count(session) == 0


def test_session_after_the_program_ended_is_refused(api, session, clinic):
    _, (bridge, _) = clinic.program(clinic.anne, TODAY - timedelta(days=21), weeks=2)

    response = send(api, clinic, bridge)

    assert response.status_code == 422
    assert count(session) == 0


def test_phone_clock_slightly_ahead_is_accepted(api, clinic, anne):
    done_at = datetime.now(UTC) + timedelta(minutes=2)

    assert send(api, clinic, anne[1][0], done_at=done_at.isoformat()).status_code == 201


@pytest.mark.parametrize(
    "fields",
    [
        {"pain_level": 11},
        {"pain_level": -1},
        {"done_at": "2026-12-01T10:00:00"},
        {"extra": "x"},
    ],
    ids=["douleur-11", "douleur-negative", "sans-fuseau", "champ-inconnu"],
)
def test_invalid_session_is_refused(api, session, clinic, anne, fields):
    assert send(api, clinic, anne[1][0], **fields).status_code == 422
    assert count(session) == 0


def test_patient_unchecks_a_session(api, session, clinic, anne):
    log_id = uuid.uuid4()
    send(api, clinic, anne[1][0], log_id=log_id)

    response = api.delete(f"{API}/logs/{log_id}", headers=clinic.headers(clinic.anne))

    assert response.status_code == 204
    assert count(session) == 0


def test_cannot_uncheck_another_patients_session(api, session, clinic, anne):
    _, (bob_bridge, _) = clinic.program(clinic.bob)
    log_id = uuid.uuid4()
    send(api, clinic, bob_bridge, clinic.bob, log_id=log_id)

    for target in (log_id, uuid.uuid4()):
        response = api.delete(f"{API}/logs/{target}", headers=clinic.headers(clinic.anne))
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "session_log_not_found"
    assert count(session) == 1


def test_patient_only_sees_their_own_program(api, clinic, anne):
    bob_program, _ = clinic.program(clinic.bob, notes="Notes de Bob")

    body = api.get(API, headers=clinic.headers(clinic.bob)).json()

    assert body["id"] == str(bob_program.id)
    assert body["notes"] == "Notes de Bob"
