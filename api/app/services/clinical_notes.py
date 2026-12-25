"""Notes cliniques SOAP : écriture, lecture et signature (B-CLN-02, B-CLN-03, B-CLN-04).

Écrire : seulement le thérapeute du rendez-vous, une fois celui-ci terminé.
Lire : tout thérapeute qui suit le patient ; un brouillon reste visible de son seul auteur.
Chaque accès, même refusé, est inscrit au journal d'audit avant de répondre.

Appelé par : app/routers/therapist.py (/therapist/appointments/{id}/notes, /therapist/notes/{id}).
Côté web : web/src/pages/therapist/SessionPage.jsx.
"""

import uuid
from datetime import UTC, datetime
from typing import NoReturn

from sqlalchemy import Row, Select, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.encryption import decrypt, encrypt
from app.core.errors import ConflictError, NotFoundError
from app.models import Appointment, ClinicalNote, Patient, Therapist
from app.schemas.clinical import SoapContent
from app.services.appointment_status import change_status
from app.services.audit import Actor, record_access
from app.services.care import get_therapist, in_care_of


class AppointmentNotFoundError(NotFoundError):
    code = "appointment_not_found"
    message = "Rendez-vous introuvable"


class AppointmentNotCompletedError(ConflictError):
    code = "appointment_not_completed"
    message = "La note s'écrit une fois le rendez-vous terminé"


class DraftExistsError(ConflictError):
    code = "note_draft_exists"
    message = "Un brouillon existe déjà : modifiez-le ou signez-le"


class NoteNotFoundError(NotFoundError):
    code = "note_not_found"
    message = "Note introuvable"


class NoteSignedError(ConflictError):
    code = "note_signed"
    message = "Une note signée ne change plus : ajoutez un addenda"


def complete_appointment(session: Session, actor: Actor, appointment_id: uuid.UUID) -> None:
    """Le thérapeute termine son rendez-vous : la note peut alors s'écrire."""
    therapist = get_therapist(session, actor.user_id)
    appointment = own_appointment(session, therapist, appointment_id)
    change_status(session, appointment, "completed", actor=actor.user_id, role="therapist")
    record_access(
        session,
        actor,
        "appointment.complete",
        appointment.patient_id,
        "appointment",
        appointment.id,
    )
    session.commit()


def write_note(
    session: Session,
    actor: Actor,
    appointment_id: uuid.UUID,
    content: SoapContent,
    sign: bool,
) -> ClinicalNote:
    """Première note du rendez-vous, ou addenda de la dernière si elle est signée."""
    therapist = get_therapist(session, actor.user_id)
    appointment = own_appointment(session, therapist, appointment_id)
    if appointment.status != "completed":
        raise AppointmentNotCompletedError
    latest = session.scalar(
        select(ClinicalNote)
        .where(ClinicalNote.appointment_id == appointment.id)
        .order_by(ClinicalNote.version.desc())
        .limit(1)
    )
    if latest is not None and latest.signed_at is None:
        raise DraftExistsError
    note = ClinicalNote(
        # Connu avant l'écriture : le chiffrement est lié à l'identifiant de la note.
        id=uuid.uuid4(),
        appointment_id=appointment.id,
        therapist_id=therapist.id,
        version=latest.version + 1 if latest else 1,
        amends_note_id=latest.id if latest else None,
        signed_at=datetime.now(UTC) if sign else None,
    )
    seal(note, content)
    session.add(note)
    session.flush()
    action = "note.create_signed" if sign else "note.create"
    record_access(session, actor, action, appointment.patient_id, "clinical_note", note.id)
    session.commit()
    return note


def update_draft(
    session: Session, actor: Actor, note_id: uuid.UUID, content: SoapContent
) -> ClinicalNote:
    """Remplace le contenu d'un brouillon du thérapeute connecté ; une note signée est figée."""
    note, patient_id = own_draft(session, actor, note_id)
    seal(note, content)
    record_access(session, actor, "note.update", patient_id, "clinical_note", note.id)
    session.commit()
    return note


def sign_note(session: Session, actor: Actor, note_id: uuid.UUID) -> ClinicalNote:
    """Signe un brouillon : la note ne peut plus être modifiée."""
    note, patient_id = own_draft(session, actor, note_id)
    note.signed_at = datetime.now(UTC)
    record_access(session, actor, "note.sign", patient_id, "clinical_note", note.id)
    session.commit()
    return note


def read_note(session: Session, actor: Actor, note_id: uuid.UUID) -> Row:
    """Note, nom de l'auteur et contenu déchiffré, pour un thérapeute qui suit le patient."""
    therapist = get_therapist(session, actor.user_id)
    row = session.execute(readable_notes(therapist).where(ClinicalNote.id == note_id)).one_or_none()
    if row is None:
        deny(session, actor, "note.read_denied", note_id)
    note, _, patient_id = row
    record_access(session, actor, "note.read", patient_id, "clinical_note", note.id)
    session.commit()
    return row


def list_notes(session: Session, actor: Actor, appointment_id: uuid.UUID) -> list[Row]:
    """Versions d'une note, sans leur contenu, dans l'ordre."""
    therapist = get_therapist(session, actor.user_id)
    patient_id = session.scalar(
        select(Appointment.patient_id)
        .join(Patient, Patient.id == Appointment.patient_id)
        .where(Appointment.id == appointment_id, in_care_of(therapist.id))
    )
    if patient_id is None:
        raise AppointmentNotFoundError
    rows = session.execute(
        readable_notes(therapist)
        .where(ClinicalNote.appointment_id == appointment_id)
        .order_by(ClinicalNote.version)
    ).all()
    record_access(session, actor, "note.list", patient_id, "appointment", appointment_id)
    session.commit()
    return list(rows)


def readable_notes(therapist: Therapist) -> Select:
    """Notes des patients suivis ; un brouillon seulement pour son auteur."""
    author = aliased(Therapist)
    return (
        select(ClinicalNote, author, Appointment.patient_id)
        .join(Appointment, Appointment.id == ClinicalNote.appointment_id)
        .join(Patient, Patient.id == Appointment.patient_id)
        .join(author, author.id == ClinicalNote.therapist_id)
        .where(
            in_care_of(therapist.id),
            or_(ClinicalNote.signed_at.is_not(None), ClinicalNote.therapist_id == therapist.id),
        )
    )


def own_appointment(session: Session, therapist: Therapist, appointment_id: uuid.UUID):
    """Rendez-vous de ce thérapeute, verrouillé : deux notes simultanées passent en ordre."""
    appointment = session.scalar(
        select(Appointment)
        .where(Appointment.id == appointment_id, Appointment.therapist_id == therapist.id)
        .with_for_update()
    )
    if appointment is None:
        raise AppointmentNotFoundError
    return appointment


def own_draft(session: Session, actor: Actor, note_id: uuid.UUID) -> tuple[ClinicalNote, uuid.UUID]:
    """Brouillon du thérapeute connecté, verrouillé ; 404 pour une note inconnue ou d'un autre,
    409 si elle est signée.
    """
    therapist = get_therapist(session, actor.user_id)
    row = session.execute(
        select(ClinicalNote, Appointment.patient_id)
        .join(Appointment, Appointment.id == ClinicalNote.appointment_id)
        .where(ClinicalNote.id == note_id)
        .with_for_update(of=ClinicalNote)
    ).one_or_none()
    if row is None:
        raise NoteNotFoundError
    note, patient_id = row
    if note.therapist_id != therapist.id:
        # Seul l'auteur touche à sa note ; les autres ne savent même pas qu'elle existe.
        deny(session, actor, "note.write_denied", note_id, patient_id)
    if note.signed_at is not None:
        raise NoteSignedError
    return note, patient_id


def deny(
    session: Session,
    actor: Actor,
    action: str,
    note_id: uuid.UUID,
    patient_id: uuid.UUID | None = None,
) -> NoReturn:
    """Refus journalisé ; même réponse pour une note inconnue et pour une note interdite."""
    if patient_id is None:
        patient_id = session.scalar(
            select(Appointment.patient_id)
            .join(ClinicalNote, ClinicalNote.appointment_id == Appointment.id)
            .where(ClinicalNote.id == note_id)
        )
    if patient_id is not None:
        record_access(session, actor, action, patient_id, "clinical_note", note_id)
        session.commit()
    raise NoteNotFoundError


def seal(note: ClinicalNote, content: SoapContent) -> None:
    """Chiffre le contenu ; l'identifiant de la note doit déjà être connu."""
    note.content_encrypted = encrypt(content.model_dump_json(), note_context(note))


def read_content(note: ClinicalNote) -> SoapContent:
    """Déchiffre le contenu SOAP d'une note."""
    return SoapContent.model_validate_json(decrypt(note.content_encrypted, note_context(note)))


def note_context(note: ClinicalNote) -> str:
    """Contexte de chiffrement de la note : lie le contenu chiffré à cette note précise."""
    # Un contenu copié vers une autre note devient illisible.
    return f"clinical_notes.content:{note.id}"
