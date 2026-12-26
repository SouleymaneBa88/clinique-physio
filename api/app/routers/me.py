"""Routes du patient sur lui-même (/me) : ses rendez-vous et leurs reçus, son programme
d'exercices et les séances faites, ses demandes liées à la vie privée et l'export de ses
données.

Fonctionnalités : B-BKG-05 et B-BKG-10 (rendez-vous, reçus), B-EXE-03 (programme), B-ADM-04 (vie
privée, côté patient). Côté web : web/src/api/me.js et web/src/api/privacy.js, utilisés par
PortalPage, AppointmentsPage, ProgramPage et SettingsPage. Côté mobile : AppointmentsScreen. Toutes
les routes exigent le rôle patient et ne renvoient que ses propres données.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse

from app.routers.dependencies import CurrentActor, CurrentUser, DbSession, require_role
from app.schemas.pages import Page, Paging
from app.schemas.privacy import PatientPrivacyRequest, PrivacyRequestCreate
from app.schemas.programs import PatientProgram, PatientProgramItem, SessionLog, SessionLogRequest
from app.schemas.schedule import PatientAppointment
from app.services import privacy, programs, receipts, schedule
from app.services.patient_changes import changeable
from app.services.payments import FREE_CANCELLATION

router = APIRouter(prefix="/me", tags=["Patient"], dependencies=[Depends(require_role("patient"))])


@router.get("/appointments", summary="Lister ses rendez-vous")
def list_appointments(
    session: DbSession,
    user: CurrentUser,
    page: Paging,
    period: Annotated[
        Literal["upcoming", "past"], Query(description="À venir ou passés")
    ] = "upcoming",
) -> Page[PatientAppointment]:
    """Rendez-vous du patient connecté, à venir ou passés, paginés."""
    rows, total = schedule.patient_appointments(
        session, user.id, period == "past", page.limit, page.offset
    )
    return Page[PatientAppointment](
        items=[appointment_body(*row) for row in rows],
        total=total,
        **page.model_dump(),
    )


@router.get("/appointments/{appointment_id}", summary="Lire un de ses rendez-vous")
def read_appointment(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> PatientAppointment:
    """Seulement les siens : 404 pour celui d'un autre patient, comme pour un inconnu."""
    return appointment_body(*schedule.patient_appointment(session, actor, appointment_id))


@router.get(
    "/receipts/{appointment_id}.pdf",
    summary="Télécharger le reçu d'un rendez-vous",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "Reçu en PDF"}},
)
def download_receipt(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> Response:
    """Reçu pour l'assurance d'un rendez-vous terminé : clinique, thérapeute et permis,
    service, date, prix et paiements, sans information clinique. 404 pour le rendez-vous
    d'un autre patient, comme pour un inconnu ; 409 `receipt_not_available` avant la fin
    du rendez-vous."""
    receipt = receipts.patient_receipt(session, actor, appointment_id)
    return Response(
        receipt.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{receipt.filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/program", summary="Lire son programme d'exercices")
def read_program(session: DbSession, user: CurrentUser) -> PatientProgram:
    """Le programme en cours, sinon le prochain : 404 `no_program` s'il n'y en a aucun."""
    current = programs.current_program(session, user.id)
    program, author = current.program, current.therapist
    return PatientProgram(
        id=program.id,
        therapist_name=f"{author.first_name} {author.last_name}",
        start_date=program.start_date,
        end_date=programs.end_date(program),
        weeks=program.weeks,
        week=current.week,
        notes=programs.read_notes(program),
        items=[
            PatientProgramItem(
                id=item.id,
                exercise_id=exercise.id,
                name_fr=exercise.name_fr,
                name_en=exercise.name_en,
                description_fr=exercise.description_fr,
                description_en=exercise.description_en,
                instructions_fr=exercise.instructions_fr,
                instructions_en=exercise.instructions_en,
                image_url=exercise.image_url,
                sets=item.sets,
                reps=item.reps,
                frequency=item.frequency,
                position=item.position,
                done_this_week=done,
                last_done_at=last,
            )
            for item, exercise, done, last in current.items
        ],
    )


@router.post(
    "/program/logs",
    status_code=status.HTTP_201_CREATED,
    summary="Noter une séance d'exercices",
    responses={200: {"description": "Séance déjà notée avec cet identifiant"}},
)
def log_session(
    data: SessionLogRequest, session: DbSession, user: CurrentUser, response: Response
) -> SessionLog:
    """Coche une séance, avec la douleur ressentie de 0 à 10.

    L'application crée l'identifiant : renvoyer la même séance (réseau coupé) ne crée
    pas de doublon et répond 200.
    """
    log, created = programs.log_session(session, user.id, data)
    if not created:
        response.status_code = status.HTTP_200_OK
    return SessionLog(
        id=log.id,
        program_item_id=log.program_item_id,
        done_at=log.done_at,
        pain_level=log.pain_level,
    )


@router.delete(
    "/program/logs/{log_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Décocher une séance d'exercices",
)
def remove_log(log_id: uuid.UUID, session: DbSession, user: CurrentUser) -> None:
    """Décoche une séance d'exercices que le patient avait marquée faite."""
    programs.remove_log(session, user.id, log_id)


@router.get("/privacy-requests", summary="Lister ses demandes liées à la vie privée")
def list_privacy_requests(session: DbSession, user: CurrentUser) -> list[PatientPrivacyRequest]:
    """Demandes du patient liées à la vie privée (accès, rectification, suppression) et leur
    réponse.
    """
    return privacy.own_requests(session, user.id)


@router.post(
    "/privacy-requests",
    status_code=status.HTTP_201_CREATED,
    summary="Demander l'accès, la suppression ou la rectification de ses renseignements",
)
def create_privacy_request(
    data: PrivacyRequestCreate, session: DbSession, actor: CurrentActor
) -> PatientPrivacyRequest:
    """La clinique répond dans les 30 jours. 409 `privacy_request_open` si une demande du
    même type est déjà en cours."""
    return privacy.create_request(session, actor, data)


@router.get(
    "/privacy-requests/{request_id}/export",
    summary="Télécharger l'export de ses renseignements",
    response_class=JSONResponse,
)
def download_export(request_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> JSONResponse:
    """Fichier JSON : compte, profil, consentements, rendez-vous, notes cliniques signées,
    paiements et programmes. Disponible 30 jours après une demande d'accès traitée ; sinon
    404 `export_not_found`."""
    data = privacy.download_export(session, actor, request_id)
    return JSONResponse(
        data,
        headers={
            "Content-Disposition": 'attachment; filename="mes-renseignements.json"',
            "Cache-Control": "no-store",
        },
    )


def appointment_body(appointment, therapist, service, paid_cents) -> PatientAppointment:
    """Rendez-vous tel que le patient le voit : thérapeute, service, état, dépôt payé, date
    limite sans frais, possibilité de le changer et reçu disponible.
    """
    start = appointment.during.lower
    return PatientAppointment(
        id=appointment.id,
        start=start,
        end=appointment.during.upper,
        status=appointment.status,
        therapist_id=therapist.id,
        therapist_name=f"{therapist.first_name} {therapist.last_name}",
        service_id=service.id,
        service_name_fr=service.name_fr,
        service_name_en=service.name_en,
        price_cents=appointment.price_cents,
        deposit_cents=appointment.deposit_cents,
        deposit_paid_cents=paid_cents,
        free_change_until=start - FREE_CANCELLATION,
        can_change=changeable(appointment, datetime.now(UTC)),
        receipt_available=appointment.status == "completed",
    )
