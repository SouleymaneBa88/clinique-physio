"""Attribution d'un programme d'exercices par le thérapeute (B-EXE-02, L2-16)."""

import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import func, select

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import AuditLog, Exercise, ExerciseLog, Program, ProgramItem, User
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/therapist"
TODAY = clinic_today()


def exercise(session, name, sets=3, reps=10, active=True):
    return add(
        session,
        Exercise(
            name_fr=name,
            name_en=f"{name} (EN)",
            description_fr="d",
            description_en="d",
            instructions_fr="i",
            instructions_en="i",
            default_sets=sets,
            default_reps=reps,
            is_active=active,
        ),
    )


@pytest.fixture
def clinic(session, connect):
    """Paul suit Anne. Lea ne la suit pas. Bibliothèque : pont, squat, et un exercice retiré."""

    class Clinic:
        anne = add_patient(session, add_user(session))
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")
        bridge = exercise(session, "Pont fessier", 3, 10)
        squat = exercise(session, "Squat contre le mur", 2, 8)
        retired = exercise(session, "Ancien exercice", active=False)

        def headers(self, therapist):
            return connect(session.get_one(User, therapist.user_id))

    clinic = Clinic()
    add_appointment(
        session,
        patient=clinic.anne,
        therapist=clinic.paul,
        service=add_service(session),
        start=datetime.now(UTC) - timedelta(days=3),
        status="completed",
    )
    return clinic


@pytest.fixture
def assign(api, clinic):
    def send(therapist=None, patient_id=None, **changes):
        body = {
            "start_date": str(TODAY),
            "weeks": 6,
            "notes": "Éviter de forcer sur le genou droit.",
            "items": [
                {"exercise_id": str(clinic.squat.id), "frequency": 3},
                {"exercise_id": str(clinic.bridge.id), "sets": 4, "reps": 12, "frequency": 5},
            ],
        } | changes
        return api.post(
            f"{API}/patients/{patient_id or clinic.anne.id}/programs",
            json=body,
            headers=clinic.headers(therapist or clinic.paul),
        )

    return send


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def actions(session):
    return [
        (line.action, line.resource_type)
        for line in session.scalars(select(AuditLog).order_by(AuditLog.id))
    ]


def test_library_lists_active_exercises_by_name(api, clinic):
    body = api.get(f"{API}/exercises", headers=clinic.headers(clinic.paul)).json()

    assert [e["name_fr"] for e in body["items"]] == ["Pont fessier", "Squat contre le mur"]
    assert body["total"] == 2
    assert body["items"][0]["name_en"] == "Pont fessier (EN)"
    assert (body["items"][0]["default_sets"], body["items"][0]["default_reps"]) == (3, 10)


def test_therapist_assigns_a_program_to_their_patient(assign, session, clinic):
    response = assign()

    assert response.status_code == 201
    body = response.json()
    assert (body["patient_id"], body["therapist_name"]) == (str(clinic.anne.id), "Paul Fictif")
    assert (body["start_date"], body["weeks"]) == (str(TODAY), 6)
    assert body["end_date"] == str(TODAY + timedelta(weeks=6, days=-1))
    assert body["notes"] == "Éviter de forcer sur le genou droit."
    # Ordre choisi par le thérapeute ; sans dose, celle de l'exercice.
    assert [
        (i["name_fr"], i["sets"], i["reps"], i["frequency"], i["position"]) for i in body["items"]
    ] == [
        ("Squat contre le mur", 2, 8, 3, 0),
        ("Pont fessier", 4, 12, 5, 1),
    ]
    stored = session.get(Program, uuid.UUID(body["id"]))
    assert b"genou" not in stored.notes_encrypted
    assert actions(session) == [("program.assign", "program")]


def test_program_without_notes(assign):
    assert assign(notes=None).json()["notes"] is None


def test_only_to_own_patients(assign, api, session, clinic):
    """Critère de L2-16 : Lea ne suit pas Anne. Même réponse que pour un patient inconnu."""
    refused = assign(therapist=clinic.lea)
    unknown = assign(therapist=clinic.lea, patient_id=uuid.uuid4())

    assert refused.status_code == 404
    assert refused.text == unknown.text
    assert count(session, Program) == 0
    assert actions(session) == [("program.assign_denied", None)]


@pytest.mark.parametrize("which", ["retired", "unknown"])
def test_exercise_must_be_in_the_library(assign, session, clinic, which):
    exercise_id = clinic.retired.id if which == "retired" else uuid.uuid4()

    response = assign(items=[{"exercise_id": str(exercise_id), "frequency": 3}])

    assert (response.status_code, response.json()["detail"]["code"]) == (422, "unknown_exercise")
    assert (count(session, Program), count(session, ProgramItem)) == (0, 0)


@pytest.mark.parametrize(
    "changes",
    [
        {"items": []},
        {"weeks": 0},
        {"weeks": 53},
        {"start_date": str(TODAY - timedelta(days=1))},
        {"start_date": str(TODAY + timedelta(days=61))},
        {"notes": "ligne\x00nulle"},
        {"notes": "x" * 2001},
        {"patient_id_in_body": "x"},
    ],
    ids=[
        "sans exercice",
        "0 semaine",
        "53 semaines",
        "commence hier",
        "trop loin",
        "caractère nul",
        "consignes trop longues",
        "champ inconnu",
    ],
)
def test_invalid_program_is_refused(assign, session, changes):
    assert assign(**changes).status_code == 422
    assert count(session, Program) == 0


def test_each_exercise_appears_once(assign, clinic):
    item = {"exercise_id": str(clinic.bridge.id), "frequency": 3}

    assert assign(items=[item, item]).status_code == 422


@pytest.mark.parametrize("item", [{"sets": 11}, {"reps": 0}, {"frequency": 15}])
def test_doses_are_bounded(assign, clinic, item):
    body = {"exercise_id": str(clinic.bridge.id), "frequency": 3} | item

    assert assign(items=[body]).status_code == 422


def test_at_most_twenty_exercises(assign, session):
    items = [
        {"exercise_id": str(exercise(session, f"Exercice {n}").id), "frequency": 1}
        for n in range(21)
    ]

    assert assign(items=items).status_code == 422


def test_programs_of_a_patient_newest_first(assign, api, session, clinic):
    first = assign(weeks=4).json()
    # Dans un test, tout se passe dans une transaction : même heure de création.
    session.get(Program, uuid.UUID(first["id"])).created_at -= timedelta(days=1)
    session.flush()
    second = assign(weeks=8, items=[{"exercise_id": str(clinic.bridge.id), "frequency": 2}]).json()

    body = api.get(
        f"{API}/patients/{clinic.anne.id}/programs", headers=clinic.headers(clinic.paul)
    ).json()

    assert [p["id"] for p in body] == [second["id"], first["id"]]
    assert [i["name_fr"] for i in body[1]["items"]] == ["Squat contre le mur", "Pont fessier"]
    assert actions(session)[-1] == ("program.list", None)


def test_programs_of_another_therapists_patient_are_refused(assign, api, session, clinic):
    assign()

    response = api.get(
        f"{API}/patients/{clinic.anne.id}/programs", headers=clinic.headers(clinic.lea)
    )

    assert response.status_code == 404
    assert actions(session)[-1] == ("program.list_denied", None)


def test_adherence_compares_done_and_planned_sessions_each_week(assign, api, session, clinic):
    """B-EXE-04 : séances faites et prévues, semaine par semaine, à l'heure de la clinique."""
    created = assign(weeks=3).json()
    program = session.get_one(Program, uuid.UUID(created["id"]))
    program.start_date = TODAY - timedelta(days=10)
    squat, bridge = session.scalars(
        select(ProgramItem).where(ProgramItem.program_id == program.id).order_by("position")
    )
    start = program.start_date

    def log(item, day, hour, pain=None):
        at = clinic_datetime(start + timedelta(days=day), time(hour, 30))
        add(session, ExerciseLog(program_item_id=item.id, done_at=at, pain_level=pain))

    log(squat, 0, 8, pain=4)
    log(bridge, 2, 18, pain=3)
    # Dimanche 23 h 30 à Montréal : déjà lundi en UTC, mais toujours la semaine 1.
    log(squat, 6, 23)
    log(bridge, 7, 9, pain=2)
    session.flush()

    body = api.get(
        f"{API}/patients/{clinic.anne.id}/programs", headers=clinic.headers(clinic.paul)
    ).json()

    assert body[0]["adherence"] == [
        {"week": 1, "start": str(start), "planned": 8, "done": 3, "pain_average": 3.5},
        {
            "week": 2,
            "start": str(start + timedelta(weeks=1)),
            "planned": 8,
            "done": 1,
            "pain_average": 2.0,
        },
        {
            "week": 3,
            "start": str(start + timedelta(weeks=2)),
            "planned": 8,
            "done": 0,
            "pain_average": None,
        },
    ]


def test_a_new_program_has_no_session_yet(assign):
    body = assign(weeks=2).json()

    assert [(w["week"], w["planned"], w["done"]) for w in body["adherence"]] == [
        (1, 8, 0),
        (2, 8, 0),
    ]
