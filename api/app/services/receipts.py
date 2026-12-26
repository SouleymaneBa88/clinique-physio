"""Reçus en PDF pour l'assurance (B-BKG-10).

Un reçu est offert pour un rendez-vous terminé. Il porte la clinique, le patient, le
thérapeute avec son permis, le service, la date, le prix et chaque paiement réussi, mais
aucune information clinique. Il est produit à la demande et jamais stocké : son numéro,
tiré du rendez-vous, reste le même d'un téléchargement à l'autre.

Appelé par : GET /me/receipts/{id}.pdf. Côté web : downloadReceipt dans web/src/api/me.js, depuis la
page d'un rendez-vous.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clinic_time import CLINIC_TIMEZONE
from app.core.errors import ConflictError
from app.models import Payment, Service, Therapist, User
from app.models.people import Patient
from app.services.audit import Actor, record_access
from app.services.schedule import patient_appointment

CLINIC_NAME = "Clinique Physio Mont-Royal"
CLINIC_ADDRESS = "1000, rue des Exemples, Montréal (Québec)"
# Teintes du site : vert profond et lime.
INK = (12, 46, 39)
MUTED = (88, 110, 102)
LINE = (217, 232, 225)
LIME = (212, 240, 107)

TEXTS = {
    "fr": {
        "title": "Reçu",
        "fictive": "Clinique fictive · projet étudiant · aucune valeur officielle",
        "number": "N° de reçu",
        "issued": "Émis le",
        "patient": "Patient",
        "professional": "Professionnel",
        "licence": "Permis n° {number}, Ordre professionnel de la physiothérapie du Québec",
        "care": "Soin reçu",
        "duration": "{minutes} min",
        "payments": "Paiements",
        "date": "Date",
        "description": "Description",
        "amount": "Montant",
        "price": "Prix du service",
        "paid": "Total payé",
        "due": "Solde à payer",
        "none": "Aucun paiement enregistré",
        "types": {
            "deposit": "Dépôt",
            "balance": "Solde",
            "fee": "Frais",
            "refund": "Remboursement",
        },
        "methods": {"stripe": "carte, en ligne", "cash": "comptant", "debit": "débit"},
        "tax": "Les services de physiothérapie sont exonérés de la TPS et de la TVQ.",
        "clinical": "Ce reçu ne contient aucune information clinique.",
        "professions": {
            "physiotherapist": "Physiothérapeute",
            "rehabilitation_therapist": "Thérapeute en réadaptation physique",
        },
        "months": [
            "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
            "août", "septembre", "octobre", "novembre", "décembre",
        ],
    },
    "en": {
        "title": "Receipt",
        "fictive": "Fictional clinic · student project · no official value",
        "number": "Receipt no.",
        "issued": "Issued on",
        "patient": "Patient",
        "professional": "Professional",
        "licence": "Licence no. {number}, Ordre professionnel de la physiothérapie du Québec",
        "care": "Care received",
        "duration": "{minutes} min",
        "payments": "Payments",
        "date": "Date",
        "description": "Description",
        "amount": "Amount",
        "price": "Service price",
        "paid": "Total paid",
        "due": "Balance due",
        "none": "No payment recorded",
        "types": {
            "deposit": "Deposit",
            "balance": "Balance",
            "fee": "Fee",
            "refund": "Refund",
        },
        "methods": {"stripe": "card, online", "cash": "cash", "debit": "debit"},
        "tax": "Physiotherapy services are exempt from GST and QST.",
        "clinical": "This receipt contains no clinical information.",
        "professions": {
            "physiotherapist": "Physiotherapist",
            "rehabilitation_therapist": "Physical rehabilitation therapist",
        },
        "months": [
            "January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December",
        ],
    },
}  # fmt: skip


class ReceiptNotAvailableError(ConflictError):
    code = "receipt_not_available"
    message = "Le reçu est offert une fois le rendez-vous terminé"


@dataclass(frozen=True)
class Receipt:
    """Reçu produit : numéro, nom de fichier et contenu PDF."""

    number: str
    filename: str
    content: bytes


def receipt_number(appointment_id: uuid.UUID, start: datetime) -> str:
    """Stable et unique : la date du soin, puis le début de l'identifiant du rendez-vous."""
    day = start.astimezone(CLINIC_TIMEZONE)
    return f"R-{day:%Y%m%d}-{appointment_id.hex[:8].upper()}"


def patient_receipt(session: Session, actor: Actor, appointment_id: uuid.UUID) -> Receipt:
    """Le reçu d'un rendez-vous terminé du patient connecté.

    Le rendez-vous d'un autre patient est introuvable, et la tentative est journalisée ;
    chaque téléchargement l'est aussi.
    """
    appointment, therapist, service, _ = patient_appointment(session, actor, appointment_id)
    if appointment.status != "completed":
        raise ReceiptNotAvailableError
    patient = session.get(Patient, appointment.patient_id)
    language = session.scalar(select(User.language).where(User.id == actor.user_id))
    payments = session.scalars(
        select(Payment)
        .where(Payment.appointment_id == appointment.id, Payment.status == "succeeded")
        .order_by(Payment.created_at)
    ).all()
    number = receipt_number(appointment.id, appointment.during.lower)
    content = render(
        language,
        number,
        patient,
        therapist,
        service,
        appointment.during.lower,
        appointment.during.upper,
        appointment.price_cents,
        payments,
    )
    record_access(session, actor, "receipt.download", patient.id, "appointment", appointment.id)
    session.commit()
    return Receipt(number, f"recu-{number}.pdf", content)


def money(cents: int, language: str) -> str:
    """« 1 234,50 $ » en français, « $1,234.50 » en anglais."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    if language == "fr":
        return f"{sign}{whole:,}".replace(",", "\u00a0") + f",{part:02d}\u00a0$"
    return f"{sign}${whole:,}.{part:02d}"


def long_date(moment: datetime | date, language: str) -> str:
    """Date en toutes lettres : « 1er mars 2027 » ou « March 1, 2027 »."""
    months = TEXTS[language]["months"]
    if language == "fr":
        day = "1er" if moment.day == 1 else str(moment.day)
        return f"{day} {months[moment.month - 1]} {moment.year}"
    return f"{months[moment.month - 1]} {moment.day}, {moment.year}"


def clock(moment: datetime, language: str) -> str:
    """Heure à la manière de la langue : « 14 h 05 » ou « 2:05 p.m. »."""
    if language == "fr":
        return f"{moment.hour} h {moment.minute:02d}"
    hour = moment.hour % 12 or 12
    return f"{hour}:{moment.minute:02d} {'a.m.' if moment.hour < 12 else 'p.m.'}"


def render(
    language: str,
    number: str,
    patient: Patient,
    therapist: Therapist,
    service: Service,
    start: datetime,
    end: datetime,
    price_cents: int,
    payments: list[Payment],
) -> bytes:
    """Une page au format lettre, avec les polices standard du PDF : rien à embarquer."""
    text = TEXTS[language]
    start, end = start.astimezone(CLINIC_TIMEZONE), end.astimezone(CLINIC_TIMEZONE)
    issued = datetime.now(CLINIC_TIMEZONE)

    pdf = FPDF(format="letter", unit="mm")
    pdf.set_title(f"{text['title']} {number}")
    pdf.set_author(CLINIC_NAME)
    pdf.set_creator(CLINIC_NAME)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(22, 22, 22)
    pdf.add_page()
    width = pdf.epw

    # En-tête : la clinique à gauche, le numéro à droite, sur un bandeau vert.
    pdf.set_fill_color(*INK)
    pdf.rect(0, 0, pdf.w, 46, style="F")
    pdf.set_fill_color(*LIME)
    pdf.rect(0, 46, pdf.w, 1.6, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(22, 14)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(width / 2, 8, CLINIC_NAME)
    pdf.set_font("Helvetica", "B", 22)
    pdf.cell(width / 2, 8, text["title"].upper(), align="R")
    pdf.set_xy(22, 24)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(217, 232, 225)
    pdf.cell(width / 2, 5, CLINIC_ADDRESS)
    pdf.cell(width / 2, 5, f"{text['number']} {number}", align="R")
    pdf.set_xy(22, 30)
    pdf.cell(width / 2, 5, text["fictive"])
    pdf.cell(width / 2, 5, f"{text['issued']} {long_date(issued, language)}", align="R")

    pdf.set_y(60)
    column = (width - 10) / 2
    top = pdf.get_y()
    block(pdf, 22, top, column, text["patient"], [f"{patient.first_name} {patient.last_name}"])
    block(
        pdf,
        22 + column + 10,
        top,
        column,
        text["professional"],
        [
            f"{therapist.first_name} {therapist.last_name}",
            text["professions"][therapist.profession],
            text["licence"].format(number=therapist.licence_number),
        ],
    )

    pdf.set_y(max(pdf.get_y(), top + 30) + 6)
    minutes = int((end - start).total_seconds() // 60)
    name = service.name_fr if language == "fr" else service.name_en
    block(
        pdf,
        22,
        pdf.get_y(),
        width,
        text["care"],
        [
            name,
            f"{long_date(start, language)}, {clock(start, language)} · "
            + text["duration"].format(minutes=minutes),
        ],
    )

    # Paiements
    pdf.set_y(pdf.get_y() + 8)
    heading(pdf, text["payments"])
    widths = (width * 0.28, width * 0.47, width * 0.25)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(*MUTED)
    for label, size, align in zip(
        (text["date"], text["description"], text["amount"]), widths, ("L", "L", "R"), strict=True
    ):
        pdf.cell(size, 7, label, align=align)
    pdf.ln(7)
    rule(pdf)
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(*INK)
    paid = 0
    if not payments:
        pdf.set_text_color(*MUTED)
        pdf.cell(width, 9, text["none"])
        pdf.ln(9)
        rule(pdf)
    for payment in payments:
        signed = -payment.amount_cents if payment.type == "refund" else payment.amount_cents
        paid += signed
        when = payment.created_at.astimezone(CLINIC_TIMEZONE)
        label = f"{text['types'][payment.type]} ({text['methods'][payment.method]})"
        pdf.cell(widths[0], 9, long_date(when, language))
        pdf.cell(widths[1], 9, label)
        pdf.cell(widths[2], 9, money(signed, language), align="R")
        pdf.ln(9)
        rule(pdf)

    # Totaux, alignés sous la colonne des montants.
    pdf.ln(3)
    total(pdf, widths, text["price"], money(price_cents, language), bold=False)
    total(pdf, widths, text["paid"], money(paid, language), bold=True)
    due = price_cents - paid
    if due > 0:
        total(pdf, widths, text["due"], money(due, language), bold=False)

    # Pied de page
    pdf.set_y(-38)
    rule(pdf)
    pdf.ln(3)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(width, 4.5, f"{text['tax']}\n{text['clinical']}", align="L")
    return bytes(pdf.output())


def block(pdf: FPDF, x: float, y: float, width: float, title: str, lines: list[str]) -> None:
    """Petit titre en gris, puis les lignes ; la première en gras."""
    pdf.set_xy(x, y)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(width, 5, title.upper())
    for index, line in enumerate(lines):
        pdf.set_xy(x, y + 7 + index * 6)
        pdf.set_font("Helvetica", "B" if index == 0 else "", 11 if index == 0 else 9.5)
        pdf.set_text_color(*(INK if index == 0 else MUTED))
        pdf.multi_cell(width, 5.5, line, align="L")
    pdf.set_y(y + 7 + len(lines) * 6)


def heading(pdf: FPDF, title: str) -> None:
    """Titre de section du reçu, en petites capitales grises."""
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(pdf.epw, 6, title.upper())
    pdf.ln(7)


def rule(pdf: FPDF) -> None:
    """Trait horizontal sur toute la largeur utile."""
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())


def total(pdf: FPDF, widths: tuple, label: str, amount: str, bold: bool) -> None:
    """Ligne de total alignée à droite, en gras pour le montant final."""
    pdf.set_x(pdf.l_margin + widths[0])
    pdf.set_font("Helvetica", "B" if bold else "", 12 if bold else 10.5)
    pdf.set_text_color(*INK)
    pdf.cell(widths[1], 8, label)
    pdf.cell(widths[2], 8, amount, align="R")
    pdf.ln(8)
