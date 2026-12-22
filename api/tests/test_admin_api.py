"""Gestion de la clinique par l'administrateur (B-ADM-01)."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, AuthSession, EmailToken, Room, Service, User
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
NOW = datetime.now(UTC)
PASSWORD = "Un-mot-de-passe-solide-42"

SERVICE = {
    "name_fr": "Massothérapie",
    "name_en": "Massage therapy",
    "description_fr": "Détente musculaire",
    "description_en": "Muscle relaxation",
    "duration_min": 45,
    "price_cents": 9500,
    "deposit_cents": 2000,
}
PROFILE = {
    "first_name": "Rose",
    "last_name": "Fictive",
    "profession": "physiotherapist",
    "licence_number": "12-345",
    "specialties": ["Dos et cou"],
    "languages": ["fr", "en"],
}


@pytest.fixture
def admin(session):
    return add_user(session, "direction@example.com", "admin")


@pytest.fixture
def as_admin(admin, connect):
    return connect(admin)


def actions(session, admin) -> list[str]:
    return list(
        session.scalars(
            select(AuditLog.action).where(AuditLog.actor_id == admin.id).order_by(AuditLog.id)
        )
    )


def booked(session, service, **fields):
    """Un rendez-vous réservé pour ce service : le service est alors « déjà utilisé »."""
    patient = add_patient(session, add_user(session, "anne@example.com"))
    return add_appointment(
        session,
        patient=patient,
        therapist=add_therapist(session, "paul"),
        service=service,
        start=NOW + timedelta(days=3),
        **fields,
    )


@pytest.mark.parametrize("role", ["patient", "therapist", "receptionist"])
def test_seul_l_administrateur_gere_la_clinique(api, session, connect, role):
    user = add_user(session, "quelquun@example.com", role)

    for method, path in [("get", "/services"), ("get", "/rooms"), ("get", "/staff")]:
        response = api.request(method, f"{API}/admin{path}", headers=connect(user))
        assert response.status_code == 403


# Services


def test_creer_puis_modifier_un_service(api, session, admin, as_admin):
    created = api.post(f"{API}/admin/services", json=SERVICE, headers=as_admin)
    assert created.status_code == 201
    service = created.json()
    assert (service["is_active"], service["in_use"]) == (True, False)

    changed = api.put(
        f"{API}/admin/services/{service['id']}",
        json=SERVICE | {"price_cents": 10500},
        headers=as_admin,
    )

    assert changed.json()["price_cents"] == 10500
    public = api.get(f"{API}/services").json()["items"]
    assert [s["name_fr"] for s in public] == ["Massothérapie"]
    assert actions(session, admin) == ["admin.service_created", "admin.service_updated"]


def test_un_depot_plus_grand_que_le_prix_est_refuse(api, as_admin):
    response = api.post(
        f"{API}/admin/services", json=SERVICE | {"deposit_cents": 9600}, headers=as_admin
    )

    assert response.status_code == 422


def test_un_service_jamais_reserve_est_supprime(api, session, as_admin):
    service = add_service(session)

    response = api.delete(f"{API}/admin/services/{service.id}", headers=as_admin)

    assert response.json() == {"outcome": "deleted"}
    assert session.get(Service, service.id) is None


def test_un_service_deja_utilise_est_desactive_et_non_supprime(api, session, admin, as_admin):
    service = add_service(session)
    appointment = booked(session, service)

    response = api.delete(f"{API}/admin/services/{service.id}", headers=as_admin)

    assert response.json() == {"outcome": "deactivated"}
    session.refresh(service)
    assert service.is_active is False
    assert session.get(type(appointment), appointment.id).service_id == service.id
    # Plus proposé aux patients, mais toujours listé pour l'administrateur.
    assert api.get(f"{API}/services").json()["items"] == []
    [listed] = api.get(f"{API}/admin/services", headers=as_admin).json()
    assert (listed["is_active"], listed["in_use"]) == (False, True)
    assert actions(session, admin) == ["admin.service_deactivated"]


def test_un_service_desactive_peut_etre_reactive(api, session, admin, as_admin):
    service = add_service(session, is_active=False)
    body = {
        "name_fr": service.name_fr,
        "name_en": service.name_en,
        "description_fr": service.description_fr,
        "description_en": service.description_en,
        "duration_min": service.duration_min,
        "price_cents": service.price_cents,
        "deposit_cents": service.deposit_cents,
        "is_active": True,
    }

    api.put(f"{API}/admin/services/{service.id}", json=body, headers=as_admin)

    assert len(api.get(f"{API}/services").json()["items"]) == 1
    assert actions(session, admin) == ["admin.service_activated"]


def test_un_service_inconnu_repond_404(api, as_admin):
    response = api.delete(
        f"{API}/admin/services/00000000-0000-0000-0000-000000000000", headers=as_admin
    )

    assert response.json()["detail"]["code"] == "service_not_found"


# Salles


def test_creer_une_salle_et_refuser_un_nom_en_double(api, session, admin, as_admin):
    created = api.post(f"{API}/admin/rooms", json={"name": "Salle 7"}, headers=as_admin)
    again = api.post(f"{API}/admin/rooms", json={"name": "Salle 7"}, headers=as_admin)

    assert created.status_code == 201
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "room_name_taken")
    assert actions(session, admin) == ["admin.room_created"]


def test_une_salle_deja_reservee_est_desactivee(api, session, as_admin):
    room = add(session, Room(name="Salle 8"))
    unused = add(session, Room(name="Salle 9"))
    booked(session, add_service(session), room_id=room.id)

    used = api.delete(f"{API}/admin/rooms/{room.id}", headers=as_admin)
    free = api.delete(f"{API}/admin/rooms/{unused.id}", headers=as_admin)

    assert used.json() == {"outcome": "deactivated"}
    assert free.json() == {"outcome": "deleted"}
    session.refresh(room)
    assert room.is_active is False


def test_renommer_une_salle(api, session, as_admin):
    room = add(session, Room(name="Salle 8"))

    response = api.put(
        f"{API}/admin/rooms/{room.id}",
        json={"name": "Gymnase", "is_active": True},
        headers=as_admin,
    )

    assert response.json()["name"] == "Gymnase"


# Personnel


def token_from(email) -> str:
    return re.search(r"#jeton=(\S+)", email.body).group(1)


def test_un_nouveau_membre_choisit_son_mot_de_passe_puis_configure_sa_mfa(
    api, session, admin, as_admin, outbox
):
    response = api.post(
        f"{API}/admin/staff",
        json={"email": "Accueil2@Example.com", "role": "receptionist"},
        headers=as_admin,
    )

    assert response.status_code == 201
    member = response.json()
    assert (member["email"], member["activated"], member["mfa_enabled"]) == (
        "accueil2@example.com",
        False,
        False,
    )
    [invitation] = outbox
    assert invitation.to == "accueil2@example.com"
    assert "72 heures" in invitation.body
    # Le lien dure 72 h, pas les 30 min d'un mot de passe oublié.
    link = session.scalar(select(EmailToken).where(EmailToken.user_id == member["id"]))
    assert link.expires_at - NOW > timedelta(hours=71)

    chosen = api.post(
        f"{API}/auth/reset-password", json={"token": token_from(invitation), "password": PASSWORD}
    )
    assert chosen.status_code == 204
    login = api.post(
        f"{API}/auth/login",
        json={"email": "accueil2@example.com", "password": PASSWORD, "client_app": "desktop"},
    ).json()
    # La MFA est exigée avant toute autre route du personnel.
    assert (login["mfa_required"], login["mfa_configured"]) == (True, False)
    assert actions(session, admin) == ["admin.staff_created.receptionist"]


def test_creer_un_therapeute_avec_son_permis_et_ses_services(api, session, as_admin):
    service = add_service(session)

    response = api.post(
        f"{API}/admin/staff",
        json={
            "email": "rose@example.com",
            "role": "therapist",
            "therapist": PROFILE | {"service_ids": [str(service.id)]},
        },
        headers=as_admin,
    )

    profile = response.json()["therapist"]
    assert (profile["licence_number"], profile["service_ids"]) == ("12-345", [str(service.id)])
    team = api.get(f"{API}/therapists").json()["items"]
    assert [t["first_name"] for t in team] == ["Rose"]


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"email": "rose@example.com", "role": "therapist"}, 422),
        ({"email": "rose@example.com", "role": "admin", "therapist": PROFILE}, 422),
        ({"email": "rose@example.com", "role": "patient"}, 422),
    ],
)
def test_le_profil_va_avec_le_role_de_therapeute(api, as_admin, body, status):
    assert api.post(f"{API}/admin/staff", json=body, headers=as_admin).status_code == status


def test_une_adresse_ou_un_permis_deja_pris_sont_refuses(api, session, as_admin, outbox):
    first = {"email": "rose@example.com", "role": "therapist", "therapist": PROFILE}
    assert api.post(f"{API}/admin/staff", json=first, headers=as_admin).status_code == 201
    outbox.clear()
    taken = {"email": "ROSE@example.com", "role": "receptionist"}
    # Même permis, écrit en minuscules : c'est le même numéro.
    licence = first | {
        "email": "lea@example.com",
        "therapist": PROFILE | {"licence_number": "12-345 "},
    }

    email = api.post(f"{API}/admin/staff", json=taken, headers=as_admin)
    permit = api.post(f"{API}/admin/staff", json=licence, headers=as_admin)

    assert email.json()["detail"]["code"] == "email_taken"
    assert permit.json()["detail"]["code"] == "licence_taken"
    assert outbox == []
    assert session.scalar(select(User).where(User.email == "lea@example.com")) is None


def test_un_service_inconnu_est_refuse_pour_un_therapeute(api, as_admin):
    body = {
        "email": "rose@example.com",
        "role": "therapist",
        "therapist": PROFILE | {"service_ids": ["00000000-0000-0000-0000-000000000000"]},
    }

    response = api.post(f"{API}/admin/staff", json=body, headers=as_admin)

    assert response.json()["detail"]["code"] == "unknown_service"


def update(api, headers, user, **changes):
    body = {"role": user.role, "language": user.language, "is_active": user.is_active}
    return api.put(f"{API}/admin/staff/{user.id}", json=body | changes, headers=headers)


def test_un_compte_desactive_perd_toutes_ses_sessions(api, session, admin, as_admin, connect):
    desk = add_user(session, "accueil@example.com", "receptionist", password_hash="x")
    desk_headers = connect(desk)
    assert api.get(f"{API}/desk/schedule", headers=desk_headers).status_code != 401

    response = update(api, as_admin, desk, is_active=False)

    assert response.json()["is_active"] is False
    assert api.get(f"{API}/desk/schedule", headers=desk_headers).status_code == 401
    sessions = session.scalars(select(AuthSession).where(AuthSession.user_id == desk.id)).all()
    assert all(s.revoked_at is not None for s in sessions)
    assert actions(session, admin) == ["admin.account_deactivated"]


def test_un_therapeute_desactive_disparait_de_l_equipe_publique(api, session, as_admin):
    paul = add_therapist(session, "paul")
    user = session.get_one(User, paul.user_id)

    update(api, as_admin, user, is_active=False)

    assert api.get(f"{API}/therapists").json()["items"] == []


def test_un_changement_de_role_est_journalise(api, session, admin, as_admin):
    desk = add_user(session, "accueil@example.com", "receptionist")

    response = update(api, as_admin, desk, role="admin")

    assert response.json()["role"] == "admin"
    assert actions(session, admin) == ["admin.role_changed.admin"]


def test_le_role_de_therapeute_ne_se_change_pas(api, session, as_admin):
    paul = add_therapist(session, "paul")
    desk = add_user(session, "accueil@example.com", "receptionist")

    left = update(api, as_admin, session.get_one(User, paul.user_id), role="admin")
    became = update(api, as_admin, desk, role="therapist")

    assert left.json()["detail"]["code"] == "therapist_role_locked"
    assert became.json()["detail"]["code"] == "therapist_role_locked"


@pytest.mark.parametrize("changes", [{"role": "receptionist"}, {"is_active": False}])
def test_on_ne_se_retire_pas_soi_meme_l_administration(api, admin, as_admin, changes):
    response = update(api, as_admin, admin, **changes)

    assert response.json()["detail"]["code"] == "own_account"


def test_modifier_le_profil_d_un_therapeute(api, session, admin, as_admin):
    paul = add_therapist(session, "paul")
    service = add_service(session)
    user = session.get_one(User, paul.user_id)

    response = update(
        api,
        as_admin,
        user,
        therapist=PROFILE | {"first_name": "Paulo", "service_ids": [str(service.id)]},
    )

    profile = response.json()["therapist"]
    assert (profile["first_name"], profile["service_ids"]) == ("Paulo", [str(service.id)])
    assert actions(session, admin) == ["admin.therapist_updated"]


def test_la_liste_annonce_les_rendez_vous_a_venir_d_un_therapeute(api, session, as_admin):
    appointment = booked(session, add_service(session))

    staff = api.get(f"{API}/admin/staff", headers=as_admin).json()

    [paul] = [m for m in staff if m["therapist"]]
    assert paul["therapist"]["id"] == str(appointment.therapist_id)
    assert paul["upcoming_appointments"] == 1
    assert {m["role"] for m in staff} == {"admin", "therapist"}


def test_renvoyer_l_invitation(api, session, admin, as_admin, outbox):
    desk = add_user(session, "accueil@example.com", "receptionist")

    response = api.post(f"{API}/admin/staff/{desk.id}/invitation", headers=as_admin)

    assert response.status_code == 204
    assert [e.to for e in outbox] == ["accueil@example.com"]
    assert actions(session, admin) == ["admin.invitation_sent"]


def test_un_patient_n_est_pas_un_membre_du_personnel(api, session, as_admin):
    anne = add_user(session, "anne@example.com")

    response = update(api, as_admin, anne, role="receptionist")

    assert response.status_code == 404
