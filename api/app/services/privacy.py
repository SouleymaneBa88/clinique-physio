"""Demandes liées à la vie privée (B-ADM-04, Loi 25).

Le patient demande l'accès à ses renseignements, leur suppression ou leur rectification ;
l'administrateur répond dans les 30 jours. Une suppression efface le compte et les
coordonnées ; le dossier clinique et les pièces comptables, que la loi oblige à garder,
sont conservés et la réponse dit pourquoi.

Appelé par : /me/privacy-requests (patient) et /admin/privacy-requests (administrateur). Côté web :
web/src/pages/SettingsPage.jsx (patient), web/src/pages/admin/PrivacyPage.jsx (administrateur) et
web/src/api/privacy.js.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import (
    Appointment,
    ClinicalNote,
    Consent,
    Exercise,
    ExerciseLog,
    Patient,
    Payment,
    PrivacyRequest,
    Program,
    ProgramItem,
    Service,
    Therapist,
    User,
)
from app.schemas.privacy import (
    AdminPrivacyRequest,
    PatientPrivacyRequest,
    PrivacyDecision,
    PrivacyRequestCreate,
)
from app.services.admin import revoke_access
from app.services.audit import Actor, record_access
from app.services.clinical_notes import read_content
from app.services.email import Email
from app.services.email_texts import privacy_answer_email, privacy_deleted_email
from app.services.patients import read_emergency_contact
from app.services.programs import read_notes

# Loi 25, art. 32 : répondre au plus tard 30 jours après la réception de la demande.
RESPONSE_DELAY = timedelta(days=30)
# L'export reste téléchargeable 30 jours ; ensuite, une nouvelle demande le refait.
EXPORT_DAYS = timedelta(days=30)
OPEN = ("received", "in_progress")
# Rendez-vous qui bloquent une suppression tant qu'ils ne sont pas annulés.
UPCOMING = ("held", "pending_payment", "confirmed", "checked_in")
# Un rendez-vous qui a eu lieu, ou qui a été pris, fait partie du dossier.
RECORDED = (
    "confirmed",
    "checked_in",
    "completed",
    "no_show",
    "cancelled_by_patient",
    "cancelled_by_clinic",
)

KEPT = {
    "fr": {
        "record": "Votre dossier clinique (rendez-vous, notes de séance et programmes) est "
        "conservé 5 ans après votre dernier service, comme l'exige le Règlement sur les "
        "dossiers de l'Ordre professionnel de la physiothérapie du Québec. Il reste lié à "
        "votre nom et à votre date de naissance, et n'est consulté que par les thérapeutes "
        "qui vous ont suivi.",
        "payments": "Vos paiements sont conservés 6 ans, comme l'exigent les règles fiscales.",
        "nothing": "Aucun dossier clinique n'existait : votre nom et votre date de naissance "
        "sont aussi effacés.",
    },
    "en": {
        "record": "Your clinical record (appointments, session notes and programs) is kept for "
        "5 years after your last service, as required by the records regulation of the Ordre "
        "professionnel de la physiothérapie du Québec. It stays linked to your name and date "
        "of birth, and only the therapists who treated you can open it.",
        "payments": "Your payments are kept for 6 years, as required by tax rules.",
        "nothing": "There was no clinical record: your name and date of birth are erased too.",
    },
}


class RequestOpenError(ConflictError):
    code = "privacy_request_open"
    message = "Une demande du même type est déjà en cours"


class RequestNotFoundError(NotFoundError):
    code = "privacy_request_not_found"
    message = "Demande introuvable"


class RequestClosedError(ConflictError):
    code = "privacy_request_closed"
    message = "Cette demande est déjà terminée"


class ResponseRequiredError(AppError):
    status_code = 422
    code = "response_required"
    message = "Écrivez la réponse au patient : elle est obligatoire pour refuser ou rectifier"


class UpcomingAppointmentsError(ConflictError):
    code = "upcoming_appointments"
    message = "Annulez d'abord les rendez-vous à venir de ce patient"


class ExportNotFoundError(NotFoundError):
    code = "export_not_found"
    message = "Aucun export disponible : faites une demande d'accès"


def now() -> datetime:
    """Heure actuelle en UTC ; isolée pour que les tests puissent la fixer."""
    return datetime.now(UTC)


# Côté patient


def own_patient(session: Session, user_id: uuid.UUID) -> Patient:
    """Profil patient du compte connecté ; 404 s'il n'en a pas."""
    patient = session.scalar(select(Patient).where(Patient.user_id == user_id))
    if patient is None:
        raise RequestNotFoundError
    return patient


def create_request(
    session: Session, actor: Actor, data: PrivacyRequestCreate
) -> PatientPrivacyRequest:
    """Enregistre une demande du patient connecté ; une seule demande ouverte par type."""
    patient = own_patient(session, actor.user_id)
    request = PrivacyRequest(patient_id=patient.id, type=data.type, details=data.details)
    try:
        with session.begin_nested():
            session.add(request)
            session.flush()
    except IntegrityError as error:
        raise RequestOpenError from error
    record_access(
        session, actor, f"privacy.{data.type}_requested", patient.id, "privacy_request", request.id
    )
    session.commit()
    session.refresh(request)
    return patient_view(request)


def own_requests(session: Session, user_id: uuid.UUID) -> list[PatientPrivacyRequest]:
    """Les demandes du patient connecté, la plus récente d'abord."""
    patient = own_patient(session, user_id)
    requests = session.scalars(
        select(PrivacyRequest)
        .where(PrivacyRequest.patient_id == patient.id)
        .order_by(PrivacyRequest.requested_at.desc())
    )
    return [patient_view(request) for request in requests]


def export_ready(request: PrivacyRequest) -> bool:
    """Vrai si l'export d'une demande d'accès terminée est encore téléchargeable (30 jours)."""
    return (
        request.type == "access"
        and request.status == "completed"
        and request.completed_at is not None
        and now() - request.completed_at <= EXPORT_DAYS
    )


def patient_view(request: PrivacyRequest) -> PatientPrivacyRequest:
    """Demande telle que le patient la voit, avec son échéance de réponse."""
    return PatientPrivacyRequest(
        id=request.id,
        type=request.type,
        status=request.status,
        details=request.details,
        requested_at=request.requested_at,
        due_at=request.requested_at + RESPONSE_DELAY,
        completed_at=request.completed_at,
        response=request.response,
        export_available=export_ready(request),
    )


def download_export(session: Session, actor: Actor, request_id: uuid.UUID) -> dict:
    """Tout ce que la clinique détient sur le patient, notes cliniques signées comprises."""
    patient = own_patient(session, actor.user_id)
    request = session.get(PrivacyRequest, request_id)
    if request is None or request.patient_id != patient.id or not export_ready(request):
        raise ExportNotFoundError
    data = patient_export(session, patient)
    record_access(
        session, actor, "privacy.export_downloaded", patient.id, "privacy_request", request.id
    )
    session.commit()
    return data


def patient_export(session: Session, patient: Patient) -> dict:
    """Export JSON des renseignements du patient : compte, profil, consentements, rendez-vous,
    notes cliniques, paiements et programmes d'exercices.
    """
    user = session.get(User, patient.user_id)
    contact = read_emergency_contact(patient)
    appointments = session.execute(
        select(Appointment, Service, Therapist)
        .join(Service, Service.id == Appointment.service_id)
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .where(Appointment.patient_id == patient.id)
        .order_by(Appointment.during)
    ).all()
    ids = [appointment.id for appointment, _, _ in appointments]
    notes = session.scalars(
        select(ClinicalNote)
        .where(ClinicalNote.appointment_id.in_(ids), ClinicalNote.signed_at.is_not(None))
        .order_by(ClinicalNote.appointment_id, ClinicalNote.version)
    ).all()
    payments = session.scalars(
        select(Payment).where(Payment.appointment_id.in_(ids)).order_by(Payment.created_at)
    ).all()
    programs = session.execute(
        select(Program, Therapist)
        .join(Therapist, Therapist.id == Program.therapist_id)
        .where(Program.patient_id == patient.id)
        .order_by(Program.start_date)
    ).all()
    items = session.execute(
        select(ProgramItem, Exercise)
        .join(Exercise, Exercise.id == ProgramItem.exercise_id)
        .where(ProgramItem.program_id.in_([program.id for program, _ in programs]))
        .order_by(ProgramItem.position)
    ).all()
    logs = session.scalars(
        select(ExerciseLog)
        .where(ExerciseLog.program_item_id.in_([item.id for item, _ in items]))
        .order_by(ExerciseLog.done_at)
    ).all()
    consents = session.scalars(select(Consent).where(Consent.user_id == user.id)).all()
    name = {
        therapist.id: f"{therapist.first_name} {therapist.last_name}"
        for _, _, therapist in appointments
    }
    name |= {
        therapist.id: f"{therapist.first_name} {therapist.last_name}" for _, therapist in programs
    }
    return {
        "exported_at": now().isoformat(),
        "account": {
            "email": user.email,
            "language": user.language,
            "created_at": user.created_at.isoformat(),
        },
        "profile": {
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "date_of_birth": patient.date_of_birth.isoformat(),
            "phone": patient.phone,
            "emergency_contact": contact.model_dump() if contact else None,
        },
        "consents": [
            {
                "type": consent.type,
                "version": consent.version,
                "granted_at": consent.granted_at.isoformat(),
                "revoked_at": consent.revoked_at.isoformat() if consent.revoked_at else None,
            }
            for consent in consents
        ],
        "appointments": [
            {
                "start": appointment.during.lower.isoformat(),
                "end": appointment.during.upper.isoformat(),
                "status": appointment.status,
                "service": service.name_fr,
                "therapist": name[therapist.id],
                "price_cents": appointment.price_cents,
            }
            for appointment, service, therapist in appointments
        ],
        "clinical_notes": [
            {
                "appointment_start": next(
                    a.during.lower.isoformat()
                    for a, _, _ in appointments
                    if a.id == note.appointment_id
                ),
                "therapist": name.get(note.therapist_id),
                "version": note.version,
                "signed_at": note.signed_at.isoformat(),
                **read_content(note).model_dump(),
            }
            for note in notes
        ],
        "payments": [
            {
                "type": payment.type,
                "method": payment.method,
                "status": payment.status,
                "amount_cents": payment.amount_cents,
                "created_at": payment.created_at.isoformat(),
            }
            for payment in payments
        ],
        "exercise_programs": [
            {
                "therapist": name[therapist.id],
                "start_date": program.start_date.isoformat(),
                "weeks": program.weeks,
                "notes": read_notes(program),
                "exercises": [
                    {
                        "name": exercise.name_fr,
                        "sets": item.sets,
                        "reps": item.reps,
                        "frequency_per_week": item.frequency,
                        "sessions": [
                            {"done_at": log.done_at.isoformat(), "pain_level": log.pain_level}
                            for log in logs
                            if log.program_item_id == item.id
                        ],
                    }
                    for item, exercise in items
                    if item.program_id == program.id
                ],
            }
            for program, therapist in programs
        ],
    }


# Côté administrateur


@dataclass(frozen=True)
class Context:
    """Ce qui décide d'une suppression : rendez-vous à venir et dossier à conserver."""

    upcoming: int
    has_record: bool
    has_payments: bool


def context(session: Session, patient_id: uuid.UUID) -> Context:
    """Faits utiles à l'administrateur avant de répondre : rendez-vous à venir, dossier clinique
    et paiements à conserver.
    """
    upcoming = session.scalar(
        select(func.count()).where(
            Appointment.patient_id == patient_id,
            Appointment.status.in_(UPCOMING),
            func.upper(Appointment.during) > func.now(),
        )
    )
    has_record = session.scalar(
        select(
            exists().where(Appointment.patient_id == patient_id, Appointment.status.in_(RECORDED))
            | exists().where(Program.patient_id == patient_id)
        )
    )
    has_payments = session.scalar(
        select(
            exists()
            .where(Payment.appointment_id == Appointment.id)
            .where(Appointment.patient_id == patient_id)
        )
    )
    return Context(upcoming=upcoming, has_record=bool(has_record), has_payments=bool(has_payments))


def list_requests(session: Session, state: str) -> list[AdminPrivacyRequest]:
    """Les demandes ouvertes d'abord, de l'échéance la plus proche à la plus lointaine."""
    query = (
        select(PrivacyRequest, Patient, User)
        .join(Patient, Patient.id == PrivacyRequest.patient_id)
        .join(User, User.id == Patient.user_id)
    )
    if state == "open":
        query = query.where(PrivacyRequest.status.in_(OPEN))
    elif state == "closed":
        query = query.where(PrivacyRequest.status.not_in(OPEN))
    rows = session.execute(
        query.order_by(PrivacyRequest.status.in_(OPEN).desc(), PrivacyRequest.requested_at.desc())
    ).all()
    views = [admin_view(session, *row) for row in rows]
    return sorted(views, key=lambda v: (v.status not in OPEN, v.due_at if v.status in OPEN else 0))


def admin_view(
    session: Session, request: PrivacyRequest, patient: Patient, user: User
) -> AdminPrivacyRequest:
    """Demande telle que l'administrateur la voit : patient, contexte, échéance et personne qui
    l'a traitée.
    """
    facts = context(session, patient.id)
    handler = session.get(User, request.handled_by) if request.handled_by else None
    base = patient_view(request)
    return AdminPrivacyRequest(
        **base.model_dump(),
        patient_id=patient.id,
        patient_name=f"{patient.first_name} {patient.last_name}",
        patient_email=user.email,
        overdue=request.status in OPEN and now() > base.due_at,
        handled_by_email=handler.email if handler else None,
        upcoming_appointments=facts.upcoming,
        has_clinical_record=facts.has_record,
    )


def decide(
    session: Session, actor: Actor, request_id: uuid.UUID, decision: PrivacyDecision
) -> tuple[AdminPrivacyRequest, Email | None]:
    """Prend en charge, traite ou refuse une demande, et prépare le courriel au patient.

    Un refus ou une rectification demande une réponse. Une suppression est refusée tant
    que le patient a des rendez-vous à venir ; elle efface le compte et garde le dossier
    clinique et les paiements le temps que la loi l'exige, ce que la réponse explique."""
    request = session.scalar(
        select(PrivacyRequest).where(PrivacyRequest.id == request_id).with_for_update()
    )
    if request is None:
        raise RequestNotFoundError
    if request.status not in OPEN:
        raise RequestClosedError
    patient = session.get(Patient, request.patient_id)
    user = session.get(User, patient.user_id)
    address, language = user.email, user.language
    request.handled_by = actor.user_id
    message = None

    if decision.status == "in_progress":
        request.status = "in_progress"
    elif decision.status == "refused":
        if not decision.response:
            raise ResponseRequiredError
        close(request, "refused", decision.response)
        message = privacy_answer_email(address, language, refused=True)
    elif request.type == "deletion":
        facts = context(session, patient.id)
        if facts.upcoming:
            raise UpcomingAppointmentsError
        kept = erase(session, patient, user, facts, language)
        close(request, "completed", "\n\n".join(filter(None, [decision.response, kept])))
        message = privacy_deleted_email(address, language, kept)
    else:
        if request.type == "rectification" and not decision.response:
            raise ResponseRequiredError
        close(request, "completed", decision.response)
        message = privacy_answer_email(address, language, refused=False)

    record_access(
        session,
        actor,
        f"privacy.request_{decision.status}",
        patient.id,
        "privacy_request",
        request.id,
    )
    session.commit()
    return admin_view(session, request, patient, user), message


def close(request: PrivacyRequest, status: str, response: str | None) -> None:
    """Ferme la demande avec son statut et la réponse écrite au patient."""
    request.status = status
    request.response = response
    request.completed_at = now()


def erase(session: Session, patient: Patient, user: User, facts: Context, language: str) -> str:
    """Ferme le compte et efface les coordonnées ; renvoie ce qui est conservé et pourquoi."""
    revoke_access(session, user)
    user.email = f"supprime-{user.id}@anonyme.invalid"
    user.password_hash = None
    user.mfa_secret_encrypted = None
    user.mfa_enabled_at = None
    user.mfa_last_step = None
    user.is_active = False
    patient.phone = ""
    patient.emergency_contact_encrypted = None
    texts = KEPT[language]
    kept = []
    if facts.has_record:
        kept.append(texts["record"])
    else:
        patient.first_name = "Patient"
        patient.last_name = "anonymisé"
        patient.date_of_birth = date(1900, 1, 1)
        kept.append(texts["nothing"])
    if facts.has_payments:
        kept.append(texts["payments"])
    return "\n\n".join(kept)
