"""Demandes liées à la vie privée (B-ADM-04) et registre des incidents (B-ADM-05), Loi 25."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.models import AuditLog, ClinicalNote, Payment, PrivacyRequest, User
from app.schemas.clinical import SoapContent
from app.services.clinical_notes import seal
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
NOW = datetime.now(UTC)
SOAP = SoapContent(
    subjective="Douleur au genou droit en montant l'escalier.",
    objective="Flexion à 110 degrés.",
    assessment="Syndrome fémoro-patellaire.",
    plan="Renforcement du quadriceps, revoir dans deux semaines.",
)


@pytest.fixture
def admin(session):
    return add_user(session, "direction@example.com", "admin")


@pytest.fixture
def as_admin(admin, connect):
    return connect(admin)


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session, "anne@example.com"))


@pytest.fixture
def as_anne(anne, session, connect):
    return connect(session.get(User, anne.user_id))


def ask(api, headers, kind="access", details=None):
    body = {"type": kind} | ({"details": details} if details else {})
    return api.post(f"{API}/me/privacy-requests", json=body, headers=headers)


def decide(api, headers, request_id, status, response=None):
    body = {"status": status} | ({"response": response} if response else {})
    return api.post(
        f"{API}/admin/privacy-requests/{request_id}/decision", json=body, headers=headers
    )


def visit(session, patient, days=-10, status="completed"):
    return add_appointment(
        session,
        patient=patient,
        therapist=add_therapist(session, f"paul{uuid.uuid4().hex[:6]}"),
        service=add_service(session),
        start=NOW + timedelta(days=days),
        status=status,
    )


@pytest.mark.parametrize("role", ["patient", "therapist", "receptionist"])
def test_seul_l_administrateur_traite_les_demandes_et_le_registre(api, session, connect, role):
    headers = connect(add_user(session, "quelquun@example.com", role))

    for path in ["/privacy-requests", "/incidents"]:
        assert api.get(f"{API}/admin{path}", headers=headers).status_code == 403


def test_seul_un_patient_fait_une_demande(api, as_admin):
    assert ask(api, as_admin).status_code == 403


# Le patient demande


def test_le_patient_demande_l_acces_et_voit_l_echeance(api, session, anne, as_anne):
    created = ask(api, as_anne)

    assert created.status_code == 201
    request = created.json()
    assert (request["status"], request["export_available"]) == ("received", False)
    due = datetime.fromisoformat(request["due_at"]) - datetime.fromisoformat(
        request["requested_at"]
    )
    assert due == timedelta(days=30)
    assert api.get(f"{API}/me/privacy-requests", headers=as_anne).json() == [request]
    action = session.scalar(select(AuditLog.action).where(AuditLog.patient_id == anne.id))
    assert action == "privacy.access_requested"


def test_une_seule_demande_ouverte_par_type(api, as_anne):
    assert ask(api, as_anne).status_code == 201

    again = ask(api, as_anne)

    assert (again.status_code, again.json()["detail"]["code"]) == (409, "privacy_request_open")
    assert ask(api, as_anne, "deletion").status_code == 201


def test_une_rectification_dit_quoi_corriger(api, as_anne):
    assert ask(api, as_anne, "rectification").status_code == 422
    assert ask(api, as_anne, "rectification", "Mon nom s'écrit Anne-Marie.").status_code == 201


# L'administrateur traite


def test_les_demandes_ouvertes_d_abord_et_le_retard_signale(api, session, anne, as_anne, as_admin):
    late = ask(api, as_anne).json()
    ask(api, as_anne, "rectification", "Mon téléphone a changé.")
    session.execute(
        update(PrivacyRequest)
        .where(PrivacyRequest.id == uuid.UUID(late["id"]))
        .values(requested_at=NOW - timedelta(days=31))
    )

    listed = api.get(f"{API}/admin/privacy-requests", headers=as_admin).json()

    assert [row["id"] for row in listed][0] == late["id"]
    assert [row["overdue"] for row in listed] == [True, False]
    assert listed[0]["patient_name"] == "Anne Fictive"
    assert listed[0]["patient_email"] == "anne@example.com"


def test_l_acces_donne_un_export_complet_au_patient(
    api, session, anne, as_anne, as_admin, admin, outbox
):
    appointment = visit(session, anne)
    note = ClinicalNote(
        id=uuid.uuid4(),
        appointment_id=appointment.id,
        therapist_id=appointment.therapist_id,
        signed_at=NOW,
    )
    seal(note, SOAP)
    add(session, note)
    request = ask(api, as_anne).json()
    export = f"{API}/me/privacy-requests/{request['id']}/export"
    assert api.get(export, headers=as_anne).status_code == 404

    started = decide(api, as_admin, request["id"], "in_progress").json()
    done = decide(api, as_admin, request["id"], "completed").json()

    assert (started["status"], started["handled_by_email"]) == (
        "in_progress",
        "direction@example.com",
    )
    assert (done["status"], done["export_available"]) == ("completed", True)
    assert outbox[-1].to == "anne@example.com"
    response = api.get(export, headers=as_anne)
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["profile"]["first_name"] == "Anne"
    assert data["account"]["email"] == "anne@example.com"
    assert len(data["appointments"]) == 1
    assert data["clinical_notes"][0]["assessment"] == SOAP.assessment
    actions = session.scalars(select(AuditLog.action).where(AuditLog.patient_id == anne.id)).all()
    assert "privacy.export_downloaded" in actions


def test_l_export_d_un_autre_patient_est_introuvable(
    api, session, anne, as_anne, as_admin, connect
):
    request = ask(api, as_anne).json()
    decide(api, as_admin, request["id"], "completed")
    other = add_patient(session, add_user(session, "bob@example.com"))
    as_bob = connect(session.get(User, other.user_id))

    response = api.get(f"{API}/me/privacy-requests/{request['id']}/export", headers=as_bob)

    assert (response.status_code, response.json()["detail"]["code"]) == (404, "export_not_found")


def test_un_refus_explique_toujours_pourquoi(api, as_anne, as_admin, outbox):
    request = ask(api, as_anne, "rectification", "Changer ma date de naissance.").json()

    silent = decide(api, as_admin, request["id"], "refused")
    refused = decide(api, as_admin, request["id"], "refused", "La date est celle de votre carte.")

    assert (silent.status_code, silent.json()["detail"]["code"]) == (422, "response_required")
    assert refused.json()["status"] == "refused"
    assert "Commission d'accès" in outbox[-1].body
    again = decide(api, as_admin, request["id"], "completed", "Corrigé.")
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "privacy_request_closed")


def test_une_rectification_terminee_dit_ce_qui_est_corrige(api, as_anne, as_admin):
    request = ask(api, as_anne, "rectification", "Mon nom s'écrit Anne-Marie.").json()

    assert decide(api, as_admin, request["id"], "completed").status_code == 422
    done = decide(api, as_admin, request["id"], "completed", "Votre prénom est corrigé.").json()

    assert done["response"] == "Votre prénom est corrigé."


def test_pas_de_suppression_avec_des_rendez_vous_a_venir(api, session, anne, as_anne, as_admin):
    visit(session, anne, days=5, status="confirmed")
    request = ask(api, as_anne, "deletion").json()

    listed = api.get(f"{API}/admin/privacy-requests", headers=as_admin).json()
    response = decide(api, as_admin, request["id"], "completed")

    assert listed[0]["upcoming_appointments"] == 1
    assert (response.status_code, response.json()["detail"]["code"]) == (
        409,
        "upcoming_appointments",
    )


def test_la_suppression_ferme_le_compte_et_garde_le_dossier(
    api, session, anne, as_anne, as_admin, admin, outbox
):
    appointment = visit(session, anne)
    add(
        session,
        Payment(
            appointment_id=appointment.id,
            amount_cents=2500,
            type="deposit",
            method="stripe",
            status="succeeded",
        ),
    )
    request = ask(api, as_anne, "deletion").json()

    done = decide(api, as_admin, request["id"], "completed").json()

    user = session.get(User, anne.user_id)
    session.refresh(anne)
    assert done["status"] == "completed"
    assert "5 ans" in done["response"] and "6 ans" in done["response"]
    assert (user.is_active, user.password_hash) == (False, None)
    assert user.email.endswith("@anonyme.invalid")
    assert (anne.first_name, anne.phone) == ("Anne", "")
    assert outbox[-1].to == "anne@example.com"
    assert api.get(f"{API}/me/privacy-requests", headers=as_anne).status_code == 401


def test_sans_dossier_clinique_tout_est_anonymise(api, session, anne, as_anne, as_admin):
    request = ask(api, as_anne, "deletion").json()

    done = decide(api, as_admin, request["id"], "completed").json()

    session.refresh(anne)
    assert (anne.first_name, anne.last_name) == ("Patient", "anonymisé")
    assert "Aucun dossier clinique" in done["response"]


# Registre des incidents

INCIDENT = {
    "occurred_at": (NOW - timedelta(days=3)).isoformat(),
    "discovered_at": (NOW - timedelta(days=2)).isoformat(),
    "description": "Reçu envoyé au mauvais courriel, rappelé en 20 minutes.",
    "data_categories": ["contact", "payment", "contact"],
    "people_affected": 1,
    "risk_level": "low",
    "measures": "Confirmation du courriel à l'accueil avant tout envoi.",
}


def test_consigner_puis_completer_un_incident(api, session, admin, as_admin):
    created = api.post(f"{API}/admin/incidents", json=INCIDENT, headers=as_admin)

    assert created.status_code == 201
    entry = created.json()
    assert entry["data_categories"] == ["contact", "payment"]
    assert (entry["notice_pending"], entry["recorded_by_email"]) == (False, "direction@example.com")

    serious = api.put(
        f"{API}/admin/incidents/{entry['id']}",
        json=INCIDENT | {"risk_level": "high", "people_affected": 40},
        headers=as_admin,
    ).json()
    assert serious["notice_pending"] is True
    notified = api.put(
        f"{API}/admin/incidents/{entry['id']}",
        json=INCIDENT
        | {
            "risk_level": "high",
            "cai_notified_at": NOW.isoformat(),
            "people_notified_at": NOW.isoformat(),
        },
        headers=as_admin,
    ).json()
    assert notified["notice_pending"] is False
    assert notified["updated_at"] is not None
    assert [row["id"] for row in api.get(f"{API}/admin/incidents", headers=as_admin).json()] == [
        entry["id"]
    ]
    actions = session.scalars(
        select(AuditLog.action).where(AuditLog.actor_id == admin.id).order_by(AuditLog.id)
    ).all()
    assert actions == [
        "admin.incident_recorded",
        "admin.incident_updated",
        "admin.incident_updated",
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"discovered_at": (NOW - timedelta(days=4)).isoformat()},
        {"occurred_at": (NOW + timedelta(days=1)).isoformat()},
        {"data_categories": []},
        {"description": "Court"},
        {"risk_level": "critique"},
        {"occurred_at": "2026-12-01T10:00:00"},
    ],
)
def test_un_incident_incoherent_est_refuse(api, as_admin, change):
    response = api.post(f"{API}/admin/incidents", json=INCIDENT | change, headers=as_admin)

    assert response.status_code == 422


def test_un_incident_inconnu_est_introuvable(api, as_admin):
    response = api.put(f"{API}/admin/incidents/{uuid.uuid4()}", json=INCIDENT, headers=as_admin)

    assert (response.status_code, response.json()["detail"]["code"]) == (404, "incident_not_found")
