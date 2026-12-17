"""Défi B-D3 : accès aux dossiers, aux notes et aux documents d'un autre (IDOR).

Un test par cas du cahier des charges. Paul suit Anne ; Lea suit Bob.
Rapport : docs/challenges.md.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, ClinicalNote, User
from app.schemas.clinical import SoapContent
from app.services.clinical_notes import read_content, seal
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
PAST = datetime.now(UTC) - timedelta(days=3)
SOAP = SoapContent(subjective="S", objective="O", assessment="A", plan="P")


@pytest.fixture
def clinic(session, connect):
    class Clinic:
        anne = add_patient(session, add_user(session, "anne@example.com"))
        bob = add_patient(session, add_user(session, "bob@example.com"))
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")
        service = add_service(session)

        def visit(self, patient, therapist):
            return add_appointment(
                session,
                patient=patient,
                therapist=therapist,
                service=self.service,
                start=PAST,
                status="completed",
            )

        def note(self, appointment, therapist):
            note = ClinicalNote(
                id=uuid.uuid4(),
                appointment_id=appointment.id,
                therapist_id=therapist.id,
                signed_at=datetime.now(UTC),
            )
            seal(note, SOAP)
            return add(session, note)

        def headers(self, who):
            return connect(session.get_one(User, who.user_id))

    clinic = Clinic()
    clinic.anne_visit = clinic.visit(clinic.anne, clinic.paul)
    clinic.bob_visit = clinic.visit(clinic.bob, clinic.lea)
    clinic.bob_note = clinic.note(clinic.bob_visit, clinic.lea)
    return clinic


def same_as_unknown(api, url, headers):
    """Refus identique à une ressource inconnue : on ne devine pas qu'elle existe."""
    refused = api.get(url, headers=headers)
    unknown = api.get(url.replace(url.split("/")[-1], str(uuid.uuid4())), headers=headers)
    return refused.status_code == 404 and refused.text == unknown.text


def denied(session):
    return [
        (line.action, line.patient_id)
        for line in session.scalars(select(AuditLog).where(AuditLog.action.like("%_denied")))
    ]


def test_problem_an_identifier_alone_opens_any_note(session, clinic):
    """Le problème : chercher une note par son identifiant, sans condition sur l'appelant.

    Un identifiant se devine, se copie depuis un lien ou se lit dans un journal. Cette
    requête rend la note de Bob à n'importe qui ; l'API ne l'utilise jamais.
    """
    found = session.scalar(select(ClinicalNote).where(ClinicalNote.id == clinic.bob_note.id))

    assert read_content(found) == SOAP


def test_therapist_a_cannot_read_notes_of_b_patients(api, session, clinic):
    headers = clinic.headers(clinic.paul)

    assert same_as_unknown(api, f"{API}/therapist/notes/{clinic.bob_note.id}", headers)
    listing = api.get(f"{API}/therapist/appointments/{clinic.bob_visit.id}/notes", headers=headers)
    assert listing.status_code == 404
    assert ("note.read_denied", clinic.bob.id) in denied(session)


def test_therapist_a_cannot_open_the_record_of_b_patients(api, session, clinic):
    headers = clinic.headers(clinic.paul)

    assert same_as_unknown(api, f"{API}/therapist/patients/{clinic.bob.id}", headers)
    history = f"{API}/therapist/patients/{clinic.bob.id}/appointments"
    assert api.get(history, headers=headers).status_code == 404
    assert ("patient.read_denied", clinic.bob.id) in denied(session)


def test_therapist_a_cannot_write_on_b_patients(api, clinic):
    response = api.post(
        f"{API}/therapist/appointments/{clinic.bob_visit.id}/notes",
        json={"content": SOAP.model_dump()},
        headers=clinic.headers(clinic.paul),
    )

    assert response.status_code == 404


@pytest.mark.parametrize("role", ["receptionist", "admin"])
def test_desk_and_admin_cannot_read_any_note(api, session, connect, clinic, role):
    """B-CLN-05 : refus par rôle, avant même de chercher la note."""
    headers = connect(add_user(session, f"{role}@example.com", role))

    for url in (
        f"{API}/therapist/notes/{clinic.bob_note.id}",
        f"{API}/therapist/appointments/{clinic.bob_visit.id}/notes",
        f"{API}/therapist/patients/{clinic.bob.id}",
    ):
        assert api.get(url, headers=headers).status_code == 403


def test_patient_cannot_read_another_patients_appointment(api, session, clinic):
    """Le reçu suivra la même règle ; son test s'ajoutera avec le paiement (L2-03)."""
    anne = clinic.headers(clinic.anne)

    own = api.get(f"{API}/me/appointments/{clinic.anne_visit.id}", headers=anne)
    assert own.status_code == 200
    assert same_as_unknown(api, f"{API}/me/appointments/{clinic.bob_visit.id}", anne)
    assert ("appointment.read_denied", clinic.bob.id) in denied(session)


def test_patient_cannot_read_notes_even_their_own(api, clinic):
    """Les notes sont des documents de travail du thérapeute : aucun accès patient."""
    response = api.get(
        f"{API}/therapist/notes/{clinic.bob_note.id}", headers=clinic.headers(clinic.bob)
    )

    assert response.status_code == 403
