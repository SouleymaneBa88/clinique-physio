"""Routes de l'accueil (/desk) : horaire du jour, recherche de patients, rendez-vous,
arrivées et absences.

Fonctionnalités : B-FRD-01 à B-FRD-03. Client : l'application de bureau
(desktop/Clinique.Core/Services/ApiClient.cs, ScheduleViewModel). Toutes les routes exigent le rôle
receptionist et la MFA ; l'accueil ne voit jamais les notes cliniques.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.fields import IsoDate
from app.schemas.pages import Page, Paging
from app.schemas.schedule import (
    CancelRequest,
    DeskAppointment,
    DeskBookingRequest,
    DeskPatient,
    DeskSchedule,
    RescheduleRequest,
)
from app.services import desk, schedule
from app.services.stripe_client import GatewayFactory

router = APIRouter(
    prefix="/desk", tags=["Accueil"], dependencies=[Depends(require_role("receptionist"))]
)


@router.get("/schedule", summary="Lire l'horaire d'une journée")
def read_schedule(
    session: DbSession,
    actor: CurrentActor,
    day: Annotated[IsoDate, Query(alias="date", description="Jour à la clinique")],
) -> DeskSchedule:
    """Aucune information clinique. Chaque consultation est journalisée."""
    return DeskSchedule(
        date=day,
        appointments=[desk_body(*row) for row in schedule.desk_schedule(session, actor, day)],
    )


@router.get("/patients", summary="Chercher un patient")
def search_patients(
    session: DbSession,
    actor: CurrentActor,
    page: Paging,
    q: Annotated[
        str,
        Query(
            min_length=2,
            max_length=100,
            description="Nom, téléphone ou date de naissance (AAAA-MM-JJ)",
        ),
    ],
) -> Page[DeskPatient]:
    """Cherche un patient par nom, téléphone ou date de naissance, pour une réservation au
    téléphone.
    """
    rows, total = desk.search_patients(session, actor, q, page.limit, page.offset)
    return Page[DeskPatient](
        items=[
            DeskPatient(
                id=patient.id,
                first_name=patient.first_name,
                last_name=patient.last_name,
                date_of_birth=patient.date_of_birth,
                phone=patient.phone,
                email=email,
            )
            for patient, email in rows
        ],
        total=total,
        **page.model_dump(),
    )


@router.post(
    "/appointments",
    status_code=status.HTTP_201_CREATED,
    summary="Réserver pour un patient au téléphone",
)
def book(session: DbSession, actor: CurrentActor, request: DeskBookingRequest) -> DeskAppointment:
    """Confirmé tout de suite ; le dépôt se paie à l'arrivée (RA-B-02).

    Mêmes règles que la réservation en ligne (plage libre, au plus 60 jours à l'avance,
    3 rendez-vous à venir, évaluation initiale d'abord), sauf le délai de 48 h : l'accueil
    peut réserver le jour même.
    """
    return desk_body(*desk.book(session, actor, request))


@router.post("/appointments/{appointment_id}/reschedule", summary="Reporter un rendez-vous")
def reschedule(
    appointment_id: uuid.UUID,
    session: DbSession,
    actor: CurrentActor,
    request: RescheduleRequest,
) -> DeskAppointment:
    """Un rendez-vous confirmé, pas encore commencé, vers une plage libre."""
    return desk_body(*desk.reschedule(session, actor, appointment_id, request))


@router.post("/appointments/{appointment_id}/cancel", summary="Annuler un rendez-vous")
def cancel(
    appointment_id: uuid.UUID,
    session: DbSession,
    actor: CurrentActor,
    request: CancelRequest,
    gateway: GatewayFactory,
) -> DeskAppointment:
    """Avant le début du rendez-vous ; ensuite, c'est une arrivée ou une absence.

    Le dépôt payé en ligne est remboursé si la clinique annule, ou si le patient annule au
    moins 24 h avant ; sinon il est gardé comme frais. 503 `payment_unavailable` si Stripe
    ne répond pas : rien n'est annulé.
    """
    return desk_body(*desk.cancel(session, actor, appointment_id, request, gateway))


@router.post("/appointments/{appointment_id}/check-in", summary="Enregistrer une arrivée")
def check_in(appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> DeskAppointment:
    """Le jour même, pour un rendez-vous confirmé. Le dépôt d'une réservation
    téléphonique se paie à ce moment (RA-B-02)."""
    return desk_body(*desk.check_in(session, actor, appointment_id))


@router.post("/appointments/{appointment_id}/no-show", summary="Déclarer une absence")
def mark_no_show(
    appointment_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> DeskAppointment:
    """Refusé avant 15 minutes après l'heure prévue (B-FRD-03)."""
    return desk_body(*desk.mark_no_show(session, actor, appointment_id))


def desk_body(appointment, patient, therapist, service, room) -> DeskAppointment:
    """Ligne de l'horaire de l'accueil : rendez-vous, patient, thérapeute, service et salle."""
    return DeskAppointment(
        id=appointment.id,
        start=appointment.during.lower,
        end=appointment.during.upper,
        status=appointment.status,
        patient_id=patient.id,
        patient_name=f"{patient.first_name} {patient.last_name}",
        patient_phone=patient.phone,
        therapist_id=therapist.id,
        therapist_name=f"{therapist.first_name} {therapist.last_name}",
        service_name_fr=service.name_fr,
        service_name_en=service.name_en,
        room=room.name if room else None,
        deposit_cents=appointment.deposit_cents,
        deposit_due_at_arrival=(
            appointment.created_by != patient.user_id and appointment.deposit_cents > 0
        ),
    )
