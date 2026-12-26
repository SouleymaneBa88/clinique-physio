"""Routes du thérapeute (/therapist) : horaire, disponibilités, patients suivis, notes
cliniques et programmes d'exercices.

Fonctionnalités : B-AVL-02 (disponibilités), B-CLN-01 à B-CLN-04 (patients, dossier, notes),
B-EXE-01 à B-EXE-04 (exercices, programmes, adhésion). Côté web : web/src/api/therapist.js, utilisé
par les pages de web/src/pages/therapist/. Toutes les routes exigent le rôle therapist et la MFA ;
l'accès à un patient passe par la relation de soins (app/services/care.py).
"""

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import AvailabilityException, ClinicalNote, Therapist
from app.models import Program as ProgramRecord
from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.availability import (
    Absence,
    AbsenceRequest,
    AvailabilityResponse,
    CreatedAbsence,
    WeeklyPeriod,
    WeeklySchedule,
)
from app.schemas.clinical import Note, NoteRequest, NoteSummary, NoteUpdate
from app.schemas.fields import IsoDate
from app.schemas.pages import Page, Paging
from app.schemas.patients import CarePatient, PatientRecord
from app.schemas.programs import Exercise, Program, ProgramItem, ProgramRequest
from app.schemas.schedule import PatientVisit, TherapistAppointment, TherapistSchedule
from app.services import availability, care, clinical_notes, patients, programs, schedule

# Le rôle est exigé pour tout le groupe : une nouvelle route ne peut pas l'oublier.
router = APIRouter(
    prefix="/therapist", tags=["Thérapeute"], dependencies=[Depends(require_role("therapist"))]
)


@router.get("/schedule", summary="Lire son horaire")
def read_schedule(
    session: DbSession,
    actor: CurrentActor,
    day: Annotated[IsoDate, Query(alias="date", description="Jour à la clinique")],
) -> TherapistSchedule:
    """Seulement ses propres rendez-vous. Chaque consultation est journalisée."""
    therapist = care.get_therapist(session, actor.user_id)
    return TherapistSchedule(
        date=day,
        appointments=[
            TherapistAppointment(
                id=appointment.id,
                start=appointment.during.lower,
                end=appointment.during.upper,
                status=appointment.status,
                patient_id=patient.id,
                patient_name=f"{patient.first_name} {patient.last_name}",
                service_name_fr=service.name_fr,
                service_name_en=service.name_en,
                room=room.name if room else None,
            )
            for appointment, patient, service, room in schedule.therapist_schedule(
                session, actor, therapist.id, day
            )
        ],
    )


@router.get("/patients", summary="Lister ses patients")
def list_patients(session: DbSession, actor: CurrentActor, page: Paging) -> Page[CarePatient]:
    """Seulement les patients liés par une relation de soins, triés par nom."""
    rows, total = care.list_patients(session, actor, page.limit, page.offset)
    return Page[CarePatient](
        items=[
            CarePatient(
                id=patient.id,
                first_name=patient.first_name,
                last_name=patient.last_name,
                date_of_birth=patient.date_of_birth,
                last_visit=last_visit,
                next_visit=next_visit,
            )
            for patient, last_visit, next_visit in rows
        ],
        total=total,
        **page.model_dump(),
    )


@router.get(
    "/patients/{patient_id}/appointments", summary="Lire l'historique des rendez-vous d'un patient"
)
def read_patient_history(
    patient_id: uuid.UUID, session: DbSession, actor: CurrentActor, page: Paging
) -> Page[PatientVisit]:
    """Avec tous les thérapeutes, le plus récent d'abord. Répond 404 sans relation de soins."""
    rows, total = care.patient_history(session, actor, patient_id, page.limit, page.offset)
    return Page[PatientVisit](
        items=[
            PatientVisit(
                id=appointment.id,
                start=appointment.during.lower,
                end=appointment.during.upper,
                status=appointment.status,
                therapist_id=therapist.id,
                therapist_name=f"{therapist.first_name} {therapist.last_name}",
                service_name_fr=service.name_fr,
                service_name_en=service.name_en,
                mine=therapist.user_id == actor.user_id,
            )
            for appointment, therapist, service in rows
        ],
        total=total,
        **page.model_dump(),
    )


@router.get("/patients/{patient_id}", summary="Ouvrir le dossier d'un de ses patients")
def read_patient(patient_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> PatientRecord:
    """Répond 404 sans relation de soins. Chaque accès est journalisé."""
    patient = care.open_record(session, actor, patient_id)
    return PatientRecord(
        id=patient.id,
        first_name=patient.first_name,
        last_name=patient.last_name,
        date_of_birth=patient.date_of_birth,
        phone=patient.phone,
        emergency_contact=patients.read_emergency_contact(patient),
    )


@router.get("/availability", summary="Lire son horaire et ses absences à venir")
def read_availability(session: DbSession, actor: CurrentActor) -> AvailabilityResponse:
    """Horaire hebdomadaire du thérapeute connecté et ses absences à venir."""
    rules, absences = availability.read_availability(session, actor.user_id)
    return AvailabilityResponse(
        periods=[WeeklyPeriod.model_validate(rule) for rule in rules],
        absences=[Absence(**absence_fields(absence)) for absence in absences],
    )


@router.put(
    "/availability",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remplacer son horaire hebdomadaire",
)
def replace_schedule(data: WeeklySchedule, session: DbSession, actor: CurrentActor) -> None:
    """Les rendez-vous déjà pris ne changent pas."""
    availability.replace_schedule(session, actor, data.periods)


@router.post(
    "/availability/absences", status_code=status.HTTP_201_CREATED, summary="Ajouter une absence"
)
def add_absence(data: AbsenceRequest, session: DbSession, actor: CurrentActor) -> CreatedAbsence:
    """N'annule aucun rendez-vous : la réponse dit combien sont à déplacer."""
    absence, to_move = availability.add_absence(session, actor, data)
    return CreatedAbsence(**absence_fields(absence), appointments_to_move=to_move)


@router.delete(
    "/availability/absences/{absence_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une de ses absences",
)
def remove_absence(absence_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> None:
    """Supprime une de ses absences à venir."""
    availability.remove_absence(session, actor, absence_id)


@router.post(
    "/appointments/{appointment_id}/complete",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Terminer un de ses rendez-vous",
)
def complete_appointment(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> None:
    """Seulement après l'arrivée du patient. La note peut ensuite s'écrire."""
    clinical_notes.complete_appointment(session, actor, appointment_id)


@router.post(
    "/appointments/{appointment_id}/notes",
    status_code=status.HTTP_201_CREATED,
    summary="Rédiger une note",
)
def write_note(
    appointment_id: uuid.UUID, data: NoteRequest, session: DbSession, actor: CurrentActor
) -> Note:
    """Sur un de ses rendez-vous terminés. Si la dernière note est signée, crée un addenda."""
    note = clinical_notes.write_note(session, actor, appointment_id, data.content, data.sign)
    return note_body(note, care.get_therapist(session, actor.user_id), data.content)


@router.get("/appointments/{appointment_id}/notes", summary="Lister les notes d'un rendez-vous")
def list_notes(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> list[NoteSummary]:
    """Versions sans contenu, pour un patient suivi. Les brouillons des collègues sont cachés."""
    return [
        NoteSummary(**summary_fields(note, author))
        for note, author, _ in clinical_notes.list_notes(session, actor, appointment_id)
    ]


@router.get("/notes/{note_id}", summary="Lire une note")
def read_note(note_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> Note:
    """Pour un patient suivi. Chaque lecture, même refusée, est journalisée."""
    note, author, _ = clinical_notes.read_note(session, actor, note_id)
    return note_body(note, author, clinical_notes.read_content(note))


@router.put("/notes/{note_id}", summary="Modifier son brouillon")
def update_note(
    note_id: uuid.UUID, data: NoteUpdate, session: DbSession, actor: CurrentActor
) -> Note:
    """Remplace le contenu de son brouillon de note ; une note signée est figée."""
    note = clinical_notes.update_draft(session, actor, note_id, data.content)
    return note_body(note, care.get_therapist(session, actor.user_id), data.content)


@router.post("/notes/{note_id}/sign", summary="Signer son brouillon")
def sign_note(note_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> Note:
    """La note ne change plus ensuite ; une correction sera un addenda."""
    note = clinical_notes.sign_note(session, actor, note_id)
    return note_body(
        note, care.get_therapist(session, actor.user_id), clinical_notes.read_content(note)
    )


@router.get("/exercises", summary="Lire la bibliothèque d'exercices")
def list_exercises(session: DbSession, page: Paging) -> Page[Exercise]:
    """Exercices proposés, par nom ; ceux retirés de la bibliothèque n'y sont plus."""
    items, total = programs.list_exercises(session, page.limit, page.offset)
    return Page[Exercise](
        items=[Exercise.model_validate(item, from_attributes=True) for item in items],
        total=total,
        **page.model_dump(),
    )


@router.post(
    "/patients/{patient_id}/programs",
    status_code=status.HTTP_201_CREATED,
    summary="Attribuer un programme",
)
def assign_program(
    patient_id: uuid.UUID, data: ProgramRequest, session: DbSession, actor: CurrentActor
) -> Program:
    """Seulement à un de ses patients. Sans dose, celle de l'exercice s'applique."""
    program = programs.assign_program(session, actor, patient_id, data)
    return program_bodies(session, [(program, care.get_therapist(session, actor.user_id))])[0]


@router.get("/patients/{patient_id}/programs", summary="Lister les programmes d'un patient")
def list_programs(patient_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> list[Program]:
    """Pour un patient suivi, le plus récent d'abord. Chaque lecture est journalisée."""
    return program_bodies(session, programs.patient_programs(session, actor, patient_id))


def program_bodies(session, rows) -> list[Program]:
    """Programmes d'un patient avec leurs exercices, leurs consignes et l'adhésion semaine par
    semaine.
    """
    items = programs.program_items(session, [program.id for program, _ in rows])
    weeks = programs.adherence(session, [program for program, _ in rows])
    return [
        program_body(program, author, items[program.id], weeks[program.id])
        for program, author in rows
    ]


def program_body(
    program: ProgramRecord, author: Therapist, items: list, adherence: list[dict]
) -> Program:
    """Un programme tel que le thérapeute le voit."""
    return Program(
        id=program.id,
        patient_id=program.patient_id,
        therapist_id=author.id,
        therapist_name=f"{author.first_name} {author.last_name}",
        start_date=program.start_date,
        end_date=program.start_date + timedelta(weeks=program.weeks, days=-1),
        weeks=program.weeks,
        notes=programs.read_notes(program),
        created_at=program.created_at,
        items=[
            ProgramItem(
                id=item.id,
                exercise_id=exercise.id,
                name_fr=exercise.name_fr,
                name_en=exercise.name_en,
                sets=item.sets,
                reps=item.reps,
                frequency=item.frequency,
                position=item.position,
            )
            for item, exercise in items
        ],
        adherence=adherence,
    )


def summary_fields(note: ClinicalNote, author: Therapist) -> dict:
    """Champs communs d'une note, sans son contenu : auteur, version, note corrigée (addenda),
    dates de création et de signature.
    """
    return {
        "id": note.id,
        "appointment_id": note.appointment_id,
        "version": note.version,
        "amends_note_id": note.amends_note_id,
        "therapist_id": author.id,
        "therapist_name": f"{author.first_name} {author.last_name}",
        "signed_at": note.signed_at,
        "created_at": note.created_at,
    }


def note_body(note: ClinicalNote, author: Therapist, content) -> Note:
    """Note complète, contenu SOAP déchiffré compris."""
    return Note(**summary_fields(note, author), content=content)


def absence_fields(absence: AvailabilityException) -> dict:
    """Champs d'une absence : début, fin et motif."""
    return {
        "id": absence.id,
        "start": absence.during.lower,
        "end": absence.during.upper,
        "reason": absence.reason,
    }
