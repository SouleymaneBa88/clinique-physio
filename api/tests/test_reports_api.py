"""Tableau de bord de l'administrateur : rapports (B-ADM-02) et journal d'audit (B-ADM-03)."""

from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range

from app.core.clinic_time import clinic_datetime, clinic_today
from app.models import AuditLog, AvailabilityException, AvailabilityRule, Payment, User
from app.services.reports import monday
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1"
NOW = datetime.now(UTC)
TODAY = clinic_today()


@pytest.fixture
def admin(session):
    return add_user(session, "direction@example.com", "admin")


@pytest.fixture
def as_admin(admin, connect):
    return connect(admin)


@pytest.fixture
def patient(session):
    return add_patient(session, add_user(session, "anne@example.com"))


def period(start, end):
    return {"from": start.isoformat(), "to": end.isoformat()}


def admin_actions(session, admin):
    return list(
        session.scalars(
            select(AuditLog.action).where(AuditLog.actor_id == admin.id).order_by(AuditLog.id)
        )
    )


@pytest.mark.parametrize("role", ["patient", "therapist", "receptionist"])
def test_seul_l_administrateur_voit_le_tableau_de_bord(api, session, connect, role):
    headers = connect(add_user(session, "quelquun@example.com", role))

    for path in ["/reports/activity", "/audit", "/audit/alerts", "/audit/actions"]:
        assert api.get(f"{API}/admin{path}", headers=headers).status_code == 403


# Rapports


def test_le_rapport_compte_les_rendez_vous_annulations_et_absences(
    api, session, admin, as_admin, patient
):
    service = add_service(session)
    paul = add_therapist(session, "paul")

    def book(start, status="confirmed"):
        return add_appointment(
            session, patient=patient, therapist=paul, service=service, start=start, status=status
        )

    book(NOW - timedelta(days=3, hours=1), "completed")
    book(NOW - timedelta(days=2, hours=1), "no_show")
    book(NOW + timedelta(days=3))
    book(NOW + timedelta(hours=5), "cancelled_by_patient")  # moins de 24 h : tardive
    book(NOW + timedelta(days=4), "cancelled_by_patient")
    book(NOW + timedelta(days=5), "cancelled_by_clinic")
    book(NOW + timedelta(days=6), "expired")
    book(NOW - timedelta(days=20))  # avant la période
    start, end = TODAY - timedelta(days=13), TODAY + timedelta(days=13)

    response = api.get(f"{API}/admin/reports/activity", params=period(start, end), headers=as_admin)

    assert response.status_code == 200
    report = response.json()
    assert report["appointments"] == 3
    assert report["previous_appointments"] == 1
    assert (report["cancellations"], report["late_cancellations"]) == (3, 1)
    assert report["no_shows"] == 1
    assert report["cancellation_rate"] == 0.5
    assert report["no_show_rate"] == 0.5
    weeks = report["weeks"]
    assert weeks[0]["week_start"] == monday(start).isoformat()
    assert sum(week["appointments"] for week in weeks) == 3
    assert "patient" not in response.text
    assert admin_actions(session, admin) == ["admin.report_read"]


def test_l_occupation_compte_les_heures_offertes_moins_les_absences(
    api, session, as_admin, patient
):
    day = TODAY + timedelta(days=7)
    paul = add_therapist(session, "paul")
    add_therapist(session, "lea")
    add(
        session,
        AvailabilityRule(
            therapist_id=paul.id, weekday=day.isoweekday(), start_time=time(9), end_time=time(12)
        ),
    )
    add(
        session,
        AvailabilityException(
            therapist_id=paul.id,
            during=Range(
                clinic_datetime(day, time(10)), clinic_datetime(day, time(11)), bounds="[)"
            ),
        ),
    )
    add_appointment(
        session,
        patient=patient,
        therapist=paul,
        service=add_service(session),
        start=clinic_datetime(day, time(9)),
    )

    report = api.get(
        f"{API}/admin/reports/activity", params=period(day, day), headers=as_admin
    ).json()

    rows = {row["first_name"]: row for row in report["therapists"]}
    assert (rows["Paul"]["offered_minutes"], rows["Paul"]["booked_minutes"]) == (120, 30)
    assert rows["Paul"]["rate"] == 0.25
    assert rows["Lea"]["rate"] is None
    assert report["occupation_rate"] == 0.25


def test_un_therapeute_desactive_n_apparait_pas(api, session, as_admin):
    add_therapist(session, "paul")
    gone = add_therapist(session, "max")
    session.get(User, gone.user_id).is_active = False
    session.flush()

    report = api.get(f"{API}/admin/reports/activity", headers=as_admin).json()

    assert [row["first_name"] for row in report["therapists"]] == ["Paul"]
    assert len(report["weeks"]) == 8


def test_les_revenus_comptent_les_paiements_reussis(api, session, admin, as_admin, patient):
    service = add_service(session)
    paul = add_therapist(session, "paul")
    first, second = (
        add_appointment(
            session, patient=patient, therapist=paul, service=service, start=NOW + timedelta(days=d)
        )
        for d in (3, 4)
    )

    def pay(appointment, kind, amount, status="succeeded", method="stripe"):
        add(
            session,
            Payment(
                appointment_id=appointment.id,
                type=kind,
                amount_cents=amount,
                method=method,
                status=status,
                recorded_by=None if method == "stripe" else admin.id,
            ),
        )

    pay(first, "deposit", 2500)
    pay(second, "deposit", 2500)
    pay(first, "balance", 6500, method="cash")
    pay(second, "refund", 2500)
    pay(second, "fee", 1000, status="failed", method="debit")

    report = api.get(
        f"{API}/admin/reports/activity", params=period(TODAY, TODAY), headers=as_admin
    ).json()

    assert report["revenue"] == {
        "deposits_cents": 5000,
        "clinic_payments_cents": 6500,
        "refunds_cents": 2500,
        "net_cents": 9000,
    }


@pytest.mark.parametrize(
    "start, end",
    [
        (TODAY, TODAY - timedelta(days=1)),
        (TODAY - timedelta(days=366), TODAY),
    ],
)
def test_une_periode_invalide_est_refusee(api, as_admin, start, end):
    response = api.get(f"{API}/admin/reports/activity", params=period(start, end), headers=as_admin)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_period"


def test_un_rapport_inconnu_est_refuse(api, as_admin):
    assert api.get(f"{API}/admin/reports/patients", headers=as_admin).status_code == 422


# Journal d'audit


def staff_reads(session, user, patients, every=timedelta(seconds=10), start=None):
    """Une ligne par dossier ouvert, à intervalle régulier."""
    start = start or NOW - timedelta(hours=1)
    for index, patient in enumerate(patients):
        add(
            session,
            AuditLog(
                actor_id=user.id,
                action="patient.read",
                patient_id=patient.id,
                resource_type="patient",
                client_app="desktop",
                created_at=start + index * every,
            ),
        )


def many_patients(session, count):
    return [
        add_patient(session, add_user(session, f"patient{index}@example.com"))
        for index in range(count)
    ]


def test_le_journal_se_filtre_et_sa_lecture_est_journalisee(api, session, admin, as_admin, patient):
    paul = add_therapist(session, "paul")
    lea = add_therapist(session, "lea")
    paul_user, lea_user = (session.get(User, t.user_id) for t in (paul, lea))
    staff_reads(session, paul_user, [patient])
    staff_reads(session, lea_user, [patient])
    add(
        session,
        AuditLog(
            actor_id=paul_user.id,
            action="note.read",
            patient_id=patient.id,
            client_app="desktop",
            created_at=NOW - timedelta(days=10),
        ),
    )

    everything = api.get(f"{API}/admin/audit", headers=as_admin).json()
    paul_only = api.get(
        f"{API}/admin/audit", params={"actor_id": str(paul_user.id)}, headers=as_admin
    ).json()
    older = api.get(
        f"{API}/admin/audit",
        params=period(TODAY - timedelta(days=30), TODAY) | {"action": "note.read"},
        headers=as_admin,
    ).json()

    assert everything["total"] == 2
    assert {row["actor_email"] for row in everything["items"]} == {
        "paul@example.com",
        "lea@example.com",
    }
    assert [row["actor_email"] for row in paul_only["items"]] == ["paul@example.com"]
    assert [row["action"] for row in older["items"]] == ["note.read"]
    assert not any(row["unusual"] for row in everything["items"])
    assert admin_actions(session, admin) == ["admin.audit_read"] * 3


def test_le_journal_est_pagine_du_plus_recent_au_plus_ancien(api, session, as_admin):
    paul = add_therapist(session, "paul")
    staff_reads(session, session.get(User, paul.user_id), many_patients(session, 5))

    page = api.get(f"{API}/admin/audit", params={"limit": 2, "offset": 1}, headers=as_admin).json()

    assert page["total"] == 5
    times = [row["created_at"] for row in page["items"]]
    assert len(times) == 2 and times == sorted(times, reverse=True)


def test_vingt_dossiers_en_quinze_minutes_sont_un_acces_inhabituel(api, session, as_admin):
    patients = many_patients(session, 20)
    curious = add_user(session, "curieux@example.com", "receptionist")
    careful = add_user(session, "prudente@example.com", "receptionist")
    staff_reads(session, curious, patients, every=timedelta(seconds=30))
    # Les mêmes vingt dossiers, mais sur près d'une demi-heure : rien d'inhabituel.
    staff_reads(session, careful, patients, every=timedelta(seconds=90))

    alerts = api.get(f"{API}/admin/audit/alerts", headers=as_admin).json()
    journal = api.get(f"{API}/admin/audit", params={"limit": 50}, headers=as_admin).json()

    assert [(a["actor_email"], a["records"]) for a in alerts] == [("curieux@example.com", 20)]
    flagged = {row["actor_email"] for row in journal["items"] if row["unusual"]}
    assert flagged == {"curieux@example.com"}


def test_dix_neuf_dossiers_ne_declenchent_pas_d_alerte(api, session, as_admin):
    staff_reads(
        session, add_user(session, "curieux@example.com", "therapist"), many_patients(session, 19)
    )

    assert api.get(f"{API}/admin/audit/alerts", headers=as_admin).json() == []


def test_le_patient_qui_consulte_son_dossier_n_est_pas_signale(api, session, as_admin):
    patients = many_patients(session, 20)
    for patient in patients:
        staff_reads(session, session.get(User, patient.user_id), [patient])

    assert api.get(f"{API}/admin/audit/alerts", headers=as_admin).json() == []


def test_les_actions_du_journal_sont_listees(api, session, as_admin, patient):
    staff_reads(session, add_user(session, "accueil@example.com", "receptionist"), [patient])

    actions = api.get(f"{API}/admin/audit/actions", headers=as_admin).json()["actions"]

    assert "patient.read" in actions
