"""Relation de soins : qui peut ouvrir le dossier d'un patient (B-AUTH-05, RA-B-06)."""

import uuid

from sqlalchemy import ColumnElement, delete, exists, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.models import Appointment, CareAssignment, Patient, Therapist
from app.services.audit import Actor, record_access

# États autorisés plutôt qu'exclus : un futur état ne donnera aucun accès par oubli.
VISIT_STATUSES = ("confirmed", "checked_in", "completed", "no_show")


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
    therapist = session.scalar(select(Therapist).where(Therapist.user_id == user_id))
    if therapist is None:
        raise NoTherapistProfileError
    return therapist


def in_care_of(therapist_id: uuid.UUID) -> ColumnElement[bool]:
    """Condition SQL à ajouter à toute requête d'un thérapeute sur des patients."""
    return or_(
        exists().where(
            Appointment.patient_id == Patient.id,
            Appointment.therapist_id == therapist_id,
            Appointment.status.in_(VISIT_STATUSES),
        ),
        exists().where(
            CareAssignment.patient_id == Patient.id, CareAssignment.therapist_id == therapist_id
        ),
    )


def open_record(session: Session, actor: Actor, patient_id: uuid.UUID) -> Patient:
    """Dossier d'un patient suivi par ce thérapeute. Chaque accès est journalisé, même refusé."""
    therapist = get_therapist(session, actor.user_id)
    patient = session.scalar(
        select(Patient).where(Patient.id == patient_id, in_care_of(therapist.id))
    )
    if patient is None:
        if session.get(Patient, patient_id):
            record_access(session, actor, "patient.read_denied", patient_id)
            session.commit()
        # Même réponse pour un patient inconnu et pour celui d'un collègue.
        raise PatientNotFoundError
    record_access(session, actor, "patient.read", patient_id)
    # Enregistré avant de répondre : sans trace, pas de dossier (D4).
    session.commit()
    return patient


def assign(session: Session, actor: Actor, therapist_id: uuid.UUID, patient_id: uuid.UUID) -> None:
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
