"""Relation de soins : qui peut ouvrir le dossier d'un patient (B-AUTH-05, RA-B-06).

Appelé par : app/routers/therapist.py (patients, dossier), clinical_notes.py, programs.py et
app/routers/admin.py (assigner un patient). Côté web : web/src/pages/therapist/PatientsPage.jsx et
PatientRecordPage.jsx.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, Row, delete, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.core.errors import ForbiddenError, NotFoundError
from app.models import Appointment, CareAssignment, Patient, Service, Therapist
from app.services.audit import Actor, record_access

# États autorisés plutôt qu'exclus : un futur état ne donnera aucun accès par oubli.
VISIT_STATUSES = ("confirmed", "checked_in", "completed", "no_show")
# Une plage retenue ou non payée n'est pas encore un rendez-vous ; une annulation, si.
HISTORY_STATUSES = (*VISIT_STATUSES, "cancelled_by_patient", "cancelled_by_clinic")


class PatientNotFoundError(NotFoundError):
    code = "patient_not_found"
    message = "Patient introuvable"


class TherapistNotFoundError(NotFoundError):
    code = "therapist_not_found"
    message = "Thérapeute introuvable"


class NoTherapistProfileError(ForbiddenError):
    code = "no_therapist_profile"
    message = "Ce compte n'a pas de profil de thérapeute"


def get_therapist(session: Session, user_id: uuid.UUID) -> Therapist:
    """Le profil de thérapeute d'un compte ; erreur si le compte n'en a pas."""
    therapist = session.scalar(select(Therapist).where(Therapist.user_id == user_id))
    if therapist is None:
        raise NoTherapistProfileError
    return therapist


def in_care_of(therapist_id: uuid.UUID) -> ColumnElement[bool]:
    """Condition SQL à ajouter à toute requête d'un thérapeute sur des patients.

    Alias propre : la requête qui l'utilise peut elle-même lire les rendez-vous.
    """
    visit = aliased(Appointment)
    return or_(
        exists().where(
            visit.patient_id == Patient.id,
            visit.therapist_id == therapist_id,
            visit.status.in_(VISIT_STATUSES),
        ),
        exists().where(
            CareAssignment.patient_id == Patient.id, CareAssignment.therapist_id == therapist_id
        ),
    )


def open_record(session: Session, actor: Actor, patient_id: uuid.UUID) -> Patient:
    """Dossier d'un patient suivi par ce thérapeute. Chaque accès est journalisé, même refusé."""
    patient = check_care(session, actor, patient_id, "patient.read")
    # Enregistré avant de répondre : sans trace, pas de dossier (D4).
    session.commit()
    return patient


def check_care(
    session: Session, actor: Actor, patient_id: uuid.UUID, action: str, record: bool = True
) -> Patient:
    """Patient suivi par ce thérapeute, ou 404. Ajoute l'accès au journal ; l'appelant
    fait le commit. Un refus est enregistré tout de suite. Sans `record`, l'appelant
    inscrit lui-même une ligne plus précise.
    """
    therapist = get_therapist(session, actor.user_id)
    patient = session.scalar(
        select(Patient).where(Patient.id == patient_id, in_care_of(therapist.id))
    )
    if patient is None:
        if session.get(Patient, patient_id):
            record_access(session, actor, f"{action}_denied", patient_id)
            session.commit()
        # Même réponse pour un patient inconnu et pour celui d'un collègue.
        raise PatientNotFoundError
    if record:
        record_access(session, actor, action, patient_id)
    return patient


def list_patients(session: Session, actor: Actor, limit: int, offset: int) -> tuple[list[Row], int]:
    """Patients suivis par ce thérapeute (B-CLN-01), avec leur dernière et prochaine visite."""
    therapist = get_therapist(session, actor.user_id)
    now = datetime.now(UTC)
    start = func.lower(Appointment.during)
    mine = (Appointment.patient_id == Patient.id, Appointment.therapist_id == therapist.id)
    last_visit = (
        select(func.max(start))
        .where(*mine, Appointment.status.in_(("checked_in", "completed")), start <= now)
        .scalar_subquery()
    )
    next_visit = (
        select(func.min(start))
        .where(*mine, Appointment.status == "confirmed", start > now)
        .scalar_subquery()
    )
    query = select(Patient, last_visit, next_visit).where(in_care_of(therapist.id))
    total = session.scalar(
        select(func.count()).select_from(Patient).where(in_care_of(therapist.id))
    )
    rows = session.execute(
        query.order_by(Patient.last_name, Patient.first_name, Patient.id)
        .limit(limit)
        .offset(offset)
    ).all()
    record_access(session, actor, "therapist.patients_read", None)
    session.commit()
    return list(rows), total or 0


def patient_history(
    session: Session, actor: Actor, patient_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[Row], int]:
    """Rendez-vous d'un patient suivi, avec tous les thérapeutes : le plus récent d'abord."""
    check_care(session, actor, patient_id, "patient.history_read")
    query = (
        select(Appointment, Therapist, Service)
        .join(Therapist, Therapist.id == Appointment.therapist_id)
        .join(Service, Service.id == Appointment.service_id)
        .where(Appointment.patient_id == patient_id, Appointment.status.in_(HISTORY_STATUSES))
    )
    total = session.scalar(
        select(func.count()).select_from(query.with_only_columns(Appointment.id).subquery())
    )
    rows = session.execute(
        query.order_by(func.lower(Appointment.during).desc(), Appointment.id)
        .limit(limit)
        .offset(offset)
    ).all()
    session.commit()
    return list(rows), total or 0


def assign(session: Session, actor: Actor, therapist_id: uuid.UUID, patient_id: uuid.UUID) -> None:
    """Confie un patient à un thérapeute ; sans effet s'il l'est déjà."""
    if session.get(Therapist, therapist_id) is None:
        raise TherapistNotFoundError
    if session.get(Patient, patient_id) is None:
        raise PatientNotFoundError
    created = session.scalar(
        insert(CareAssignment)
        .values(therapist_id=therapist_id, patient_id=patient_id, assigned_by=actor.user_id)
        .on_conflict_do_nothing()
        .returning(CareAssignment.patient_id)
    )
    if created:
        record_access(session, actor, "care.assign", patient_id, "therapist", therapist_id)
    session.commit()


def unassign(
    session: Session, actor: Actor, therapist_id: uuid.UUID, patient_id: uuid.UUID
) -> None:
    """Retire l'assignation. Un rendez-vous commun garde la relation de soins."""
    removed = session.scalar(
        delete(CareAssignment)
        .where(CareAssignment.therapist_id == therapist_id, CareAssignment.patient_id == patient_id)
        .returning(CareAssignment.patient_id)
    )
    if removed:
        record_access(session, actor, "care.unassign", patient_id, "therapist", therapist_id)
    session.commit()
