import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.routers.dependencies import CurrentActor, DbSession, Sender, require_role
from app.schemas.admin import (
    AdminRoom,
    AdminService,
    Removal,
    RoomInput,
    ServiceInput,
    StaffCreate,
    StaffMember,
    StaffUpdate,
)
from app.services import admin, care

router = APIRouter(
    prefix="/admin", tags=["Administration"], dependencies=[Depends(require_role("admin"))]
)


@router.put(
    "/therapists/{therapist_id}/patients/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confier un patient à un thérapeute",
)
def assign(
    therapist_id: uuid.UUID, patient_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> None:
    care.assign(session, actor, therapist_id, patient_id)


@router.delete(
    "/therapists/{therapist_id}/patients/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un patient confié",
)
def unassign(
    therapist_id: uuid.UUID, patient_id: uuid.UUID, session: DbSession, actor: CurrentActor
) -> None:
    """Un rendez-vous commun suffit à garder l'accès."""
    care.unassign(session, actor, therapist_id, patient_id)


# Services (B-ADM-01)


@router.get("/services", summary="Lister tous les services, désactivés compris")
def list_services(session: DbSession) -> list[AdminService]:
    return admin.list_services(session)


@router.post("/services", status_code=status.HTTP_201_CREATED, summary="Créer un service")
def create_service(data: ServiceInput, session: DbSession, actor: CurrentActor) -> AdminService:
    return admin.create_service(session, actor, data)


@router.put("/services/{service_id}", summary="Modifier, désactiver ou réactiver un service")
def update_service(
    service_id: uuid.UUID, data: ServiceInput, session: DbSession, actor: CurrentActor
) -> AdminService:
    """Les rendez-vous déjà pris gardent leur prix et leur dépôt."""
    return admin.update_service(session, actor, service_id, data)


@router.delete("/services/{service_id}", summary="Supprimer un service, ou le désactiver")
def remove_service(service_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> Removal:
    """Un service déjà réservé est désactivé, jamais supprimé : `outcome` dit lequel."""
    return Removal(outcome=admin.remove_service(session, actor, service_id))


# Salles (B-ADM-01)


@router.get("/rooms", summary="Lister toutes les salles, désactivées comprises")
def list_rooms(session: DbSession) -> list[AdminRoom]:
    return admin.list_rooms(session)


@router.post("/rooms", status_code=status.HTTP_201_CREATED, summary="Créer une salle")
def create_room(data: RoomInput, session: DbSession, actor: CurrentActor) -> AdminRoom:
    """409 `room_name_taken` si le nom existe déjà."""
    return admin.create_room(session, actor, data)


@router.put("/rooms/{room_id}", summary="Renommer, désactiver ou réactiver une salle")
def update_room(
    room_id: uuid.UUID, data: RoomInput, session: DbSession, actor: CurrentActor
) -> AdminRoom:
    return admin.update_room(session, actor, room_id, data)


@router.delete("/rooms/{room_id}", summary="Supprimer une salle, ou la désactiver")
def remove_room(room_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> Removal:
    """Une salle déjà réservée est désactivée, jamais supprimée."""
    return Removal(outcome=admin.remove_room(session, actor, room_id))


# Personnel et rôles (B-ADM-01)


@router.get("/staff", summary="Lister les comptes du personnel")
def list_staff(session: DbSession) -> list[StaffMember]:
    return admin.list_staff(session)


@router.post("/staff", status_code=status.HTTP_201_CREATED, summary="Créer un compte du personnel")
def create_staff(
    data: StaffCreate,
    session: DbSession,
    actor: CurrentActor,
    send: Sender,
    tasks: BackgroundTasks,
) -> StaffMember:
    """Le compte n'a pas de mot de passe : un lien d'invitation, valable 72 h, part par courriel.

    La MFA est exigée à la première connexion. Un thérapeute a besoin de son profil, avec son
    numéro de permis (fictif). 409 `email_taken` ou `licence_taken` si déjà utilisés.
    """
    member, message = admin.create_staff(session, actor, data)
    tasks.add_task(send, message)
    return member


@router.put("/staff/{user_id}", summary="Changer le rôle, la langue ou l'état d'un compte")
def update_staff(
    user_id: uuid.UUID, data: StaffUpdate, session: DbSession, actor: CurrentActor
) -> StaffMember:
    """Un compte désactivé perd toutes ses sessions. Chaque changement de rôle est journalisé.

    Le rôle de thérapeute ne se change pas (409 `therapist_role_locked`) ; on ne change pas
    non plus son propre rôle ni ne désactive son propre compte (409 `own_account`).
    """
    return admin.update_staff(session, actor, user_id, data)


@router.post(
    "/staff/{user_id}/invitation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Renvoyer le lien pour choisir son mot de passe",
)
def resend_invitation(
    user_id: uuid.UUID,
    session: DbSession,
    actor: CurrentActor,
    send: Sender,
    tasks: BackgroundTasks,
) -> None:
    tasks.add_task(send, admin.resend_invitation(session, actor, user_id))
