"""Reçus en PDF pour l'assurance (B-BKG-10)."""

import re
import uuid
import zlib
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, ClinicalNote, Payment, User
from app.schemas.clinical import SoapContent
from app.services.clinical_notes import seal
from app.services.receipts import money, receipt_number
from tests.factories import add, add_appointment, add_patient, add_service, add_therapist, add_user

API = "/api/v1/me"
LAST_WEEK = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)  # 10 h à Montréal


def pdf_text(content: bytes) -> str:
    """Les lignes de texte du PDF, une par ligne : assez pour y chercher une phrase."""
    assert content.startswith(b"%PDF-")
    lines = []
    for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", content, re.DOTALL):
        try:
            data = zlib.decompress(stream).decode("latin-1")
        except zlib.error:
            continue
        for line in re.findall(r"\(((?:\\.|[^\\)])*)\) Tj", data):
            lines.append(re.sub(r"\\(.)", r"\1", line))
    return "\n".join(lines)


@pytest.fixture
def anne(session):
    return add_patient(session, add_user(session, "anne@example.com"))


@pytest.fixture
def as_anne(anne, session, connect):
    return connect(session.get(User, anne.user_id))


@pytest.fixture
def visit(session, anne):
    therapist = add_therapist(session, "paul")
    therapist.licence_number = "OPPQ-12345"
    appointment = add_appointment(
        session,
        patient=anne,
        therapist=therapist,
        service=add_service(session, name_fr="Évaluation initiale", duration_min=60),
        start=LAST_WEEK,
        status="completed",
    )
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
    add(
        session,
        Payment(
            appointment_id=appointment.id,
            amount_cents=1000,
            type="deposit",
            method="stripe",
            status="failed",
        ),
    )
    session.commit()
    return appointment


def test_le_recu_d_un_rendez_vous_termine(api, session, as_anne, visit):
    response = api.get(f"{API}/receipts/{visit.id}.pdf", headers=as_anne)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    number = receipt_number(visit.id, visit.during.lower)
    assert response.headers["content-disposition"] == f'attachment; filename="recu-{number}.pdf"'
    assert response.headers["cache-control"] == "no-store"
    text = pdf_text(response.content)
    for expected in (
        "Clinique Physio Mont-Royal",
        "1000, rue des Exemples",
        number,
        "Anne Fictive",
        "Paul Fictif",
        "Physioth\xe9rapeute",
        "OPPQ-12345",
        "\xc9valuation initiale",
        "14 d\xe9cembre 2026, 10 h 00",
        "60 min",
        "D\xe9p\xf4t (carte, en ligne)",
        "Total pay\xe9",
        "Solde \xe0 payer",
    ):
        assert expected in text, expected
    # Le paiement échoué ne compte pas : 25 $ payés sur 90 $, 65 $ à payer.
    assert "25,00\xa0$" in text and "65,00\xa0$" in text and "10,00\xa0$" not in text
    assert (
        session.scalar(select(AuditLog.action).order_by(AuditLog.id.desc())) == "receipt.download"
    )


def test_aucune_information_clinique(api, session, as_anne, visit):
    note = ClinicalNote(id=uuid.uuid4(), appointment_id=visit.id, therapist_id=visit.therapist_id)
    seal(
        note,
        SoapContent(
            subjective="Douleur lombaire secrète",
            objective="Flexion limitée",
            assessment="Entorse lombaire",
            plan="Renforcement",
        ),
    )
    add(session, note)
    session.commit()

    text = pdf_text(api.get(f"{API}/receipts/{visit.id}.pdf", headers=as_anne).content)

    for clinical in ("lombaire", "Entorse", "Flexion", "Renforcement"):
        assert clinical not in text


def test_en_anglais_selon_la_langue_du_compte(api, session, anne, as_anne, visit):
    session.get(User, anne.user_id).language = "en"
    session.commit()

    text = pdf_text(api.get(f"{API}/receipts/{visit.id}.pdf", headers=as_anne).content)

    assert "RECEIPT" in text
    assert "December 14, 2026, 10:00 a.m." in text
    assert "$25.00" in text


def test_le_recu_d_un_autre_patient_est_refuse(api, session, visit, connect):
    other = add_patient(session, add_user(session, "bob@example.com"))
    headers = connect(session.get(User, other.user_id))

    response = api.get(f"{API}/receipts/{visit.id}.pdf", headers=headers)

    assert response.status_code == 404
    assert session.scalar(select(AuditLog.action).order_by(AuditLog.id.desc())) == (
        "appointment.read_denied"
    )


def test_pas_de_recu_avant_la_fin(api, session, anne, as_anne):
    upcoming = add_appointment(
        session,
        patient=anne,
        therapist=add_therapist(session, "lea"),
        service=add_service(session),
        start=datetime.now(UTC) + timedelta(days=3),
    )
    session.commit()

    response = api.get(f"{API}/receipts/{upcoming.id}.pdf", headers=as_anne)

    assert (response.status_code, response.json()["detail"]["code"]) == (
        409,
        "receipt_not_available",
    )


def test_reserve_au_patient(api, session, visit, connect):
    headers = connect(add_user(session, "accueil@example.com", "receptionist"))
    assert api.get(f"{API}/receipts/{visit.id}.pdf", headers=headers).status_code == 403
    assert api.get(f"{API}/receipts/{visit.id}.pdf").status_code == 401


def test_la_liste_signale_le_recu(api, as_anne, visit):
    items = api.get(f"{API}/appointments?period=past", headers=as_anne).json()["items"]
    assert [item["receipt_available"] for item in items] == [True]


def test_montants():
    assert money(123450, "fr") == "1\xa0234,50\xa0$"
    assert money(-2500, "fr") == "-25,00\xa0$"
    assert money(123450, "en") == "$1,234.50"
