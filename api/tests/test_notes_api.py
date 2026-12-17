"""Notes SOAP par l'API : écriture, lecture, signature et journal (B-CLN-02 à 05, L2-12)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core import rate_limit
from app.core.config import Settings
from app.models import AuditLog, ClinicalNote, User
from tests.factories import add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/therapist"
PAST = datetime.now(UTC) - timedelta(days=2)
SOAP = {
    "subjective": "Douleur lombaire depuis une chute.",
    "objective": "Flexion antérieure limitée.",
    "assessment": "Entorse lombaire probable.",
    "plan": "Exercices de mobilité, revoir dans une semaine.",
}


@pytest.fixture
def clinic(session, connect):
    """Paul et Lea suivent Anne ; seul Paul a vu Anne aujourd'hui. Marc ne la suit pas."""

    class Clinic:
        anne = add_patient(session, add_user(session))
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")
        marc = add_therapist(session, "marc")
        service = add_service(session)

        def visit(self, therapist, status="completed", days=0):
            return add_appointment(
                session,
                patient=self.anne,
                therapist=therapist,
                service=self.service,
                start=PAST + timedelta(days=days),
                status=status,
            )

        def headers(self, who):
            user = session.get_one(User, getattr(who, "user_id", None) or who.id)
            return connect(user)

    clinic = Clinic()
    clinic.seen = clinic.visit(clinic.paul)
    clinic.visit(clinic.lea, "confirmed", days=10)
    return clinic


@pytest.fixture
def write(api, clinic):
    def send(appointment=None, therapist=None, content=SOAP, sign=False):
        appointment = appointment or clinic.seen
        return api.post(
            f"{API}/appointments/{appointment.id}/notes",
            json={"content": content, "sign": sign},
            headers=clinic.headers(therapist or clinic.paul),
        )

    return send


def audit(session):
    return session.scalars(select(AuditLog).order_by(AuditLog.created_at)).all()


def actions(session):
    return [line.action for line in audit(session)]


def code(response):
    return response.status_code, response.json()["detail"]["code"]


def test_therapist_writes_an_encrypted_note_and_it_is_audited(write, session, clinic):
    response = write()

    assert response.status_code == 201
    body = response.json()
    assert (body["version"], body["signed_at"], body["content"]) == (1, None, SOAP)
    assert body["therapist_name"] == "Paul Fictif"
    stored = session.scalar(
        select(ClinicalNote.content_encrypted).where(ClinicalNote.id == uuid.UUID(body["id"]))
    )
    assert b"lombaire" not in stored
    # Qui, quoi, quand, sur quel patient, depuis quelle application et quelle adresse.
    line = audit(session)[-1]
    assert (line.actor_id, line.action, line.patient_id, line.resource_id) == (
        clinic.paul.user_id,
        "note.create",
        clinic.anne.id,
        body["id"],
    )
    # L'adresse est aussi enregistrée ; le client de test n'en a pas de valide.
    assert line.client_app == "desktop"
    assert line.created_at is not None


def test_correction_after_signing_is_an_addendum(write, clinic):
    original = write(sign=True).json()
    assert original["signed_at"] is not None

    addendum = write(content=SOAP | {"plan": "Ajouter du gainage."}).json()

    assert (addendum["version"], addendum["amends_note_id"]) == (2, original["id"])


def test_only_one_draft_at_a_time(write):
    write()

    assert code(write()) == (409, "note_draft_exists")


@pytest.mark.parametrize("status", ["confirmed", "checked_in", "no_show", "cancelled_by_patient"])
def test_note_waits_for_a_completed_appointment(write, clinic, status):
    appointment = clinic.visit(clinic.paul, status, days=-5)

    assert code(write(appointment)) == (409, "appointment_not_completed")


def test_therapist_completes_the_visit_then_writes(api, write, session, clinic):
    appointment = clinic.visit(clinic.paul, "checked_in", days=-5)
    url = f"{API}/appointments/{appointment.id}/complete"
    headers = clinic.headers(clinic.paul)

    assert api.post(url, headers=headers).status_code == 204
    assert code(api.post(url, headers=headers)) == (409, "invalid_transition")
    assert write(appointment).status_code == 201
    assert "appointment.complete" in actions(session)


def test_only_the_therapist_of_the_visit_writes_or_completes(api, write, clinic):
    checked_in = clinic.visit(clinic.paul, "checked_in", days=-5)

    assert code(write(therapist=clinic.lea)) == (404, "appointment_not_found")
    response = api.post(
        f"{API}/appointments/{checked_in.id}/complete", headers=clinic.headers(clinic.lea)
    )
    assert code(response) == (404, "appointment_not_found")


def test_author_edits_and_signs_a_draft(api, write, session, clinic):
    note = write().json()
    headers = clinic.headers(clinic.paul)
    changed = SOAP | {"objective": "Flexion antérieure à 60 degrés."}

    edited = api.put(f"{API}/notes/{note['id']}", json={"content": changed}, headers=headers)
    signed = api.post(f"{API}/notes/{note['id']}/sign", headers=headers)

    assert edited.json()["content"] == changed
    assert signed.json()["signed_at"] is not None
    assert signed.json()["content"] == changed
    again = api.put(f"{API}/notes/{note['id']}", json={"content": SOAP}, headers=headers)
    assert code(again) == (409, "note_signed")
    assert code(api.post(f"{API}/notes/{note['id']}/sign", headers=headers)) == (
        409,
        "note_signed",
    )
    assert actions(session)[-2:] == ["note.update", "note.sign"]


def test_colleague_cannot_touch_someone_elses_note(api, write, session, clinic):
    note = write().json()
    headers = clinic.headers(clinic.lea)

    edit = api.put(f"{API}/notes/{note['id']}", json={"content": SOAP}, headers=headers)
    sign = api.post(f"{API}/notes/{note['id']}/sign", headers=headers)
    unknown = api.post(f"{API}/notes/{uuid.uuid4()}/sign", headers=headers)

    assert code(edit) == code(sign) == code(unknown) == (404, "note_not_found")
    assert actions(session)[-2:] == ["note.write_denied", "note.write_denied"]


def test_colleague_in_care_reads_signed_notes_but_not_drafts(api, write, session, clinic):
    draft = write().json()
    headers = clinic.headers(clinic.lea)

    assert code(api.get(f"{API}/notes/{draft['id']}", headers=headers)) == (404, "note_not_found")
    api.post(f"{API}/notes/{draft['id']}/sign", headers=clinic.headers(clinic.paul))
    response = api.get(f"{API}/notes/{draft['id']}", headers=headers)

    assert response.json()["content"] == SOAP
    assert actions(session)[-1] == "note.read"


def test_therapist_without_care_relationship_cannot_read(api, write, session, clinic):
    """Défi B-D3 : Marc ne suit pas Anne. Même réponse que pour une note inconnue."""
    note = write(sign=True).json()
    headers = clinic.headers(clinic.marc)

    refused = api.get(f"{API}/notes/{note['id']}", headers=headers)
    unknown = api.get(f"{API}/notes/{uuid.uuid4()}", headers=headers)
    listing = api.get(f"{API}/appointments/{clinic.seen.id}/notes", headers=headers)

    assert refused.status_code == unknown.status_code == 404
    assert refused.text == unknown.text
    assert code(listing) == (404, "appointment_not_found")
    line = audit(session)[-1]
    assert (line.actor_id, line.action, line.patient_id) == (
        clinic.marc.user_id,
        "note.read_denied",
        clinic.anne.id,
    )


def test_list_shows_versions_without_content(api, write, session, clinic):
    write(sign=True)
    write()
    url = f"{API}/appointments/{clinic.seen.id}/notes"

    mine = api.get(url, headers=clinic.headers(clinic.paul)).json()
    colleague = api.get(url, headers=clinic.headers(clinic.lea)).json()

    assert [n["version"] for n in mine] == [1, 2]
    assert [n["version"] for n in colleague] == [1]
    assert all("content" not in n for n in mine)
    assert actions(session)[-2:] == ["note.list", "note.list"]


@pytest.mark.parametrize("role", ["receptionist", "admin", "patient"])
def test_desk_admin_and_patient_never_read_notes(api, write, session, connect, role):
    """B-CLN-05 : l'accueil et l'administration ne lisent pas les notes cliniques."""
    note = write(sign=True).json()
    headers = connect(add_user(session, f"{role}@example.com", role))

    assert api.get(f"{API}/notes/{note['id']}", headers=headers).status_code == 403


@pytest.mark.parametrize(
    "content",
    [
        {"subjective": "", "objective": "", "assessment": "", "plan": ""},
        {"subjective": "S", "objective": "O", "assessment": "A"},
        SOAP | {"diagnostic": "inventé"},
        SOAP | {"plan": "x" * 10_001},
    ],
    ids=["vide", "partie manquante", "champ inconnu", "trop long"],
)
def test_invalid_note_is_refused(write, session, content):
    assert write(content=content).status_code == 422
    assert session.scalars(select(ClinicalNote)).all() == []


def test_audit_keeps_the_visitor_address_online(api, session, clinic, monkeypatch):
    """En ligne, l'adresse du visiteur vient du relais du site et entre au journal."""
    settings = Settings(environment="production")
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)
    headers = clinic.headers(clinic.paul) | {
        "cf-connecting-ip": "203.0.113.10",
        "x-forwarded-for": "198.51.100.7, 203.0.113.10",
    }

    api.post(
        f"{API}/appointments/{clinic.seen.id}/notes",
        json={"content": SOAP},
        headers=headers,
    )

    line = audit(session)[-1]
    assert (line.action, str(line.ip)) == ("note.create", "198.51.100.7")
