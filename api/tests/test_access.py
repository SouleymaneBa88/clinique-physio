import re
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import Range

from app.core.tokens import new_access_token
from app.main import app
from app.models import Appointment, AuditLog, AuthSession
from app.models.schedule import APPOINTMENT_STATUSES
from app.schemas.auth import EmergencyContact
from app.services import care
from app.services.patients import encrypt_emergency_contact
from tests.factories import add, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
NOW = datetime.now(UTC)
# Groupe de routes -> seul rôle autorisé.
GROUPS = {"/therapist/": "therapist", "/admin/": "admin"}


@pytest.fixture
def connect(session):
    """En-tête d'une connexion complète, second facteur compris."""

    def headers(user, mfa_verified=True):
        auth_session = add(
            session,
            AuthSession(
                user_id=user.id,
                client_app="desktop",
                mfa_verified=mfa_verified,
                expires_at=NOW + timedelta(hours=1),
            ),
        )
        return {"Authorization": f"Bearer {new_access_token(user.id, auth_session.id)}"}

    return headers


@pytest.fixture
def clinic(session, connect):
    """Anne est la patiente de Paul. Lea est thérapeute dans la même clinique."""

    class Clinic:
        patient = add_patient(session, add_user(session))
        paul = add_therapist(session, "paul")
        lea = add_therapist(session, "lea")
        admin = add_user(session, "admin@example.com", "admin")
        service = add_service(session)

        def book(self, therapist, status="confirmed", days=1):
            start = NOW + timedelta(days=days)
            return add(
                session,
                Appointment(
                    patient_id=self.patient.id,
                    therapist_id=therapist.id,
                    service_id=self.service.id,
                    during=Range(start, start + timedelta(minutes=30), bounds="[)"),
                    status=status,
                    hold_expires_at=NOW,
                    price_cents=9000,
                    deposit_cents=2500,
                    created_by=self.admin.id,
                ),
            )

        def headers(self, therapist):
            user = session.get_one(type(self.admin), therapist.user_id)
            return connect(user)

    return Clinic()


def read(api, clinic, therapist, patient_id=None):
    url = f"{API}/therapist/patients/{patient_id or clinic.patient.id}"
    return api.get(url, headers=clinic.headers(therapist))


def audit(session):
    return session.scalars(select(AuditLog).order_by(AuditLog.id)).all()


def test_therapist_opens_only_own_patients(api, session, clinic):
    """Critère de B-AUTH-05 : Lea ne peut pas ouvrir le dossier de la patiente de Paul."""
    clinic.book(clinic.paul)

    assert read(api, clinic, clinic.paul).json()["first_name"] == "Anne"
    refused = read(api, clinic, clinic.lea)
    assert refused.status_code == 404
    assert refused.text == read(api, clinic, clinic.lea, uuid.uuid4()).text

    lines = [(line.actor_id, line.action, line.patient_id) for line in audit(session)]
    assert lines == [
        (clinic.paul.user_id, "patient.read", clinic.patient.id),
        (clinic.lea.user_id, "patient.read_denied", clinic.patient.id),
    ]
    assert audit(session)[0].client_app == "desktop"


@pytest.mark.parametrize("days", [-400, 30])
@pytest.mark.parametrize("status", APPOINTMENT_STATUSES)
def test_past_and_future_visits_count(api, clinic, status, days):
    """Ni une plage non payée, ni un rendez-vous annulé, n'ouvre un dossier."""
    clinic.book(clinic.paul, status, days)

    real_visit = status in ("confirmed", "checked_in", "completed", "no_show")
    assert read(api, clinic, clinic.paul).status_code == (200 if real_visit else 404)


def test_admin_can_assign_and_remove_a_patient(api, session, clinic, connect):
    admin = connect(clinic.admin)
    url = f"{API}/admin/therapists/{clinic.lea.id}/patients/{clinic.patient.id}"

    assert api.put(url, headers=admin).status_code == 204
    assert api.put(url, headers=admin).status_code == 204
    assert read(api, clinic, clinic.lea).status_code == 200
    assert read(api, clinic, clinic.paul).status_code == 404

    assert api.delete(url, headers=admin).status_code == 204
    assert api.delete(url, headers=admin).status_code == 204
    assert read(api, clinic, clinic.lea).status_code == 404
    actions = [line.action for line in audit(session)]
    assert (actions.count("care.assign"), actions.count("care.unassign")) == (1, 1)


def test_assignment_needs_existing_people(api, clinic, connect):
    admin = connect(clinic.admin)
    unknown = uuid.uuid4()
    for therapist_id, patient_id, code in (
        (unknown, clinic.patient.id, "therapist_not_found"),
        (clinic.paul.id, unknown, "patient_not_found"),
    ):
        url = f"{API}/admin/therapists/{therapist_id}/patients/{patient_id}"
        response = api.put(url, headers=admin)
        assert (response.status_code, response.json()["detail"]["code"]) == (404, code)


def test_every_restricted_route_refuses_other_roles(api, session, connect):
    """Parcourt toutes les routes : une nouvelle route est vérifiée sans rien ajouter ici."""
    users = {
        role: connect(add_user(session, f"{role}@example.com", role))
        for role in ("patient", "therapist", "receptionist", "admin")
    }
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        group = next((g for g in GROUPS if path.startswith(API + g)), None)
        if group is None:
            continue
        url = re.sub(r"\{\w+\}", str(uuid.uuid4()), path)
        for method in operations:
            for role, headers in users.items():
                if role != GROUPS[group]:
                    response = api.request(method, url, headers=headers)
                    assert response.status_code == 403, (method, path, role)
                    checked += 1
            assert api.request(method, url).status_code == 401, (method, path)
    assert checked >= 9


def test_second_factor_is_required(api, session, clinic, connect):
    clinic.book(clinic.paul)
    user = session.get_one(type(clinic.admin), clinic.paul.user_id)
    url = f"{API}/therapist/patients/{clinic.patient.id}"

    response = api.get(url, headers=connect(user, mfa_verified=False))
    assert response.json()["detail"]["code"] == "mfa_required"


def test_role_change_applies_at_once(api, session, clinic):
    clinic.book(clinic.paul)
    headers = clinic.headers(clinic.paul)
    url = f"{API}/therapist/patients/{clinic.patient.id}"
    assert api.get(url, headers=headers).status_code == 200

    session.get_one(type(clinic.admin), clinic.paul.user_id).role = "receptionist"
    session.flush()
    assert api.get(url, headers=headers).status_code == 403


def test_therapist_without_profile_is_refused(api, session, clinic, connect):
    user = add_user(session, "sans-profil@example.com", "therapist")
    url = f"{API}/therapist/patients/{clinic.patient.id}"

    response = api.get(url, headers=connect(user))
    assert response.json()["detail"]["code"] == "no_therapist_profile"


def test_no_record_without_a_trace(api, clinic, monkeypatch):
    """D4 : si le journal ne peut pas être écrit, le dossier n'est pas renvoyé."""
    clinic.book(clinic.paul)

    def broken(*_):
        raise RuntimeError("journal indisponible")

    monkeypatch.setattr(care, "record_access", broken)
    with pytest.raises(RuntimeError):
        read(api, clinic, clinic.paul)


def test_emergency_contact_is_readable_by_the_therapist(api, session, clinic):
    contact = EmergencyContact(name="Omar Fictif", phone="5145550199")
    clinic.patient.emergency_contact_encrypted = encrypt_emergency_contact(clinic.patient, contact)
    clinic.book(clinic.paul)

    record = read(api, clinic, clinic.paul).json()
    assert record["emergency_contact"] == {"name": "Omar Fictif", "phone": "5145550199"}


def test_api_role_may_remove_an_assignment(api, session, clinic, connect):
    admin = connect(clinic.admin)
    session.execute(text("SET LOCAL ROLE clinique_api"))
    url = f"{API}/admin/therapists/{clinic.lea.id}/patients/{clinic.patient.id}"

    assert api.put(url, headers=admin).status_code == 204
    assert api.delete(url, headers=admin).status_code == 204
