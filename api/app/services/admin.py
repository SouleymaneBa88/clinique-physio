"""Gestion de la clinique par l'administrateur : services, salles et personnel (B-ADM-01).

Rien de ce qui a servi n'est supprimé : un service ou une salle déjà réservés sont
désactivés, et un compte du personnel n'est jamais effacé, car le journal d'audit et les
dossiers y renvoient. Chaque changement est journalisé, rôles compris.

Appelé par : app/routers/admin.py (/admin/services, /admin/rooms, /admin/staff). Côté web :
web/src/pages/admin/ServicesPage.jsx, RoomsPage.jsx et StaffListPage.jsx.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Appointment,
    AuthSession,
    Room,
    Service,
    Therapist,
    TherapistService,
    User,
)
from app.schemas.admin import (
    AdminRoom,
    AdminService,
    RoomInput,
    ServiceInput,
    StaffCreate,
    StaffMember,
    StaffUpdate,
    TherapistProfile,
    TherapistProfileInput,
)
from app.services.appointments import ACTIVE_STATUSES
from app.services.audit import Actor, record_access
from app.services.email import Email
from app.services.email_links import cancel_links, create_link_token
from app.services.email_texts import staff_invitation_email

# Le lien d'invitation laisse le temps de lire son courriel ; le mot de passe oublié, non.
INVITATION_LIFETIME = timedelta(hours=72)
STAFF_ROLES = ("therapist", "receptionist", "admin")


class ServiceNotFoundError(NotFoundError):
    code = "service_not_found"
    message = "Service introuvable"


class RoomNotFoundError(NotFoundError):
    code = "room_not_found"
    message = "Salle introuvable"


class StaffNotFoundError(NotFoundError):
    code = "staff_not_found"
    message = "Membre du personnel introuvable"


class RoomNameTakenError(ConflictError):
    code = "room_name_taken"
    message = "Une salle porte déjà ce nom"


class EmailTakenError(ConflictError):
    code = "email_taken"
    message = "Un compte utilise déjà cette adresse"


class LicenceTakenError(ConflictError):
    code = "licence_taken"
    message = "Ce numéro de permis appartient déjà à un autre thérapeute"


class UnknownServiceError(ConflictError):
    code = "unknown_service"
    message = "Un des services choisis n'existe pas"


class TherapistRoleError(ConflictError):
    code = "therapist_role_locked"
    message = (
        "Le rôle de thérapeute ne se change pas : ses notes et ses rendez-vous y sont liés. "
        "Créez un autre compte."
    )


class OwnAccountError(ConflictError):
    code = "own_account"
    message = "Vous ne pouvez pas changer votre propre rôle ni désactiver votre compte"


# Services


def list_services(session: Session) -> list[AdminService]:
    """Tous les services, actifs d'abord ; `in_use` dit si un rendez-vous s'y rattache."""
    used = exists().where(Appointment.service_id == Service.id)
    rows = session.execute(
        select(Service, used.label("in_use")).order_by(Service.is_active.desc(), Service.name_fr)
    ).all()
    return [admin_service(service, in_use) for service, in_use in rows]


def create_service(session: Session, actor: Actor, data: ServiceInput) -> AdminService:
    """Crée un service et l'inscrit au journal d'audit."""
    service = Service(**data.model_dump())
    session.add(service)
    session.flush()
    record_access(session, actor, "admin.service_created", None, "service", service.id)
    session.commit()
    return admin_service(service, False)


def update_service(
    session: Session, actor: Actor, service_id: uuid.UUID, data: ServiceInput
) -> AdminService:
    """Le prix d'un rendez-vous déjà pris ne change pas : il en garde une copie."""
    service = locked_service(session, service_id)
    was_active = service.is_active
    for field, value in data.model_dump().items():
        setattr(service, field, value)
    action = "admin.service_updated"
    if was_active != service.is_active:
        action = "admin.service_activated" if service.is_active else "admin.service_deactivated"
    record_access(session, actor, action, None, "service", service.id)
    session.commit()
    return admin_service(service, service_in_use(session, service.id))


def remove_service(session: Session, actor: Actor, service_id: uuid.UUID) -> str:
    """Supprime un service jamais réservé ; sinon, le désactive seulement."""
    service = locked_service(session, service_id)
    if service_in_use(session, service.id):
        service.is_active = False
        record_access(session, actor, "admin.service_deactivated", None, "service", service.id)
        session.commit()
        return "deactivated"
    session.execute(delete(TherapistService).where(TherapistService.service_id == service.id))
    session.delete(service)
    record_access(session, actor, "admin.service_deleted", None, "service", service_id)
    session.commit()
    return "deleted"


def locked_service(session: Session, service_id: uuid.UUID) -> Service:
    """Service verrouillé pour la mise à jour (SELECT … FOR UPDATE) ; 404 s'il n'existe pas."""
    service = session.scalar(select(Service).where(Service.id == service_id).with_for_update())
    if service is None:
        raise ServiceNotFoundError
    return service


def service_in_use(session: Session, service_id: uuid.UUID) -> bool:
    """Vrai si au moins un rendez-vous, même passé, renvoie à ce service."""
    return bool(session.scalar(select(exists().where(Appointment.service_id == service_id))))


def admin_service(service: Service, in_use: bool) -> AdminService:
    """Service tel que l'administration le voit, avec l'indicateur « déjà utilisé »."""
    fields = {f: getattr(service, f) for f in AdminService.model_fields if f != "in_use"}
    return AdminService(**fields, in_use=in_use)


# Salles


def list_rooms(session: Session) -> list[AdminRoom]:
    """Toutes les salles, actives d'abord ; `in_use` dit si un rendez-vous s'y rattache."""
    used = exists().where(Appointment.room_id == Room.id)
    rows = session.execute(
        select(Room, used.label("in_use")).order_by(Room.is_active.desc(), Room.name)
    ).all()
    return [admin_room(room, in_use) for room, in_use in rows]


def create_room(session: Session, actor: Actor, data: RoomInput) -> AdminRoom:
    """Crée une salle ; un nom déjà pris est refusé."""
    room = Room(name=data.name, is_active=data.is_active)
    save_room(session, room)
    record_access(session, actor, "admin.room_created", None, "room", room.id)
    session.commit()
    return admin_room(room, False)


def update_room(session: Session, actor: Actor, room_id: uuid.UUID, data: RoomInput) -> AdminRoom:
    """Une salle désactivée garde ses rendez-vous déjà pris ; elle n'en reçoit plus d'autres."""
    room = locked_room(session, room_id)
    was_active = room.is_active
    room.name, room.is_active = data.name, data.is_active
    save_room(session, room)
    action = "admin.room_updated"
    if was_active != room.is_active:
        action = "admin.room_activated" if room.is_active else "admin.room_deactivated"
    record_access(session, actor, action, None, "room", room.id)
    session.commit()
    return admin_room(room, room_in_use(session, room.id))


def remove_room(session: Session, actor: Actor, room_id: uuid.UUID) -> str:
    """Supprime une salle jamais utilisée, sinon la désactive pour garder l'historique.

    Renvoie « deleted » ou « deactivated »."""
    room = locked_room(session, room_id)
    if room_in_use(session, room.id):
        room.is_active = False
        record_access(session, actor, "admin.room_deactivated", None, "room", room.id)
        session.commit()
        return "deactivated"
    session.delete(room)
    record_access(session, actor, "admin.room_deleted", None, "room", room_id)
    session.commit()
    return "deleted"


def save_room(session: Session, room: Room) -> None:
    """Enregistre une salle ; un nom déjà pris devient RoomNameTakenError (409)."""
    try:
        with session.begin_nested():
            session.add(room)
            session.flush()
    except IntegrityError as error:
        raise RoomNameTakenError from error


def locked_room(session: Session, room_id: uuid.UUID) -> Room:
    """Salle verrouillée pour la mise à jour ; 404 si elle n'existe pas."""
    room = session.scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        raise RoomNotFoundError
    return room


def room_in_use(session: Session, room_id: uuid.UUID) -> bool:
    """Vrai si au moins un rendez-vous a été placé dans cette salle."""
    return bool(session.scalar(select(exists().where(Appointment.room_id == room_id))))


def admin_room(room: Room, in_use: bool) -> AdminRoom:
    """Salle telle que l'administration la voit, avec l'indicateur « déjà utilisée »."""
    fields = {f: getattr(room, f) for f in AdminRoom.model_fields if f != "in_use"}
    return AdminRoom(**fields, in_use=in_use)


# Personnel


def list_staff(session: Session) -> list[StaffMember]:
    """Le personnel (administration, accueil, thérapeutes), par rôle puis par courriel."""
    users = session.scalars(
        select(User).where(User.role.in_(STAFF_ROLES)).order_by(User.role, func.lower(User.email))
    ).all()
    return [staff_member(session, user) for user in users]


def create_staff(session: Session, actor: Actor, data: StaffCreate) -> tuple[StaffMember, Email]:
    """Crée le compte sans mot de passe et prépare le courriel d'invitation.

    La personne choisit son mot de passe depuis le lien, puis configure sa MFA à la première
    connexion : elle est obligatoire pour tout le personnel (B-AUTH-04).
    """
    taken = session.scalar(select(User.id).where(func.lower(User.email) == data.email))
    if taken is not None:
        raise EmailTakenError
    user = User(email=data.email, role=data.role, language=data.language)
    # Tout ou rien : un permis déjà pris n'en laisse pas un compte sans profil.
    with session.begin_nested():
        try:
            with session.begin_nested():
                session.add(user)
                session.flush()
        except IntegrityError as error:
            raise EmailTakenError from error
        if data.therapist is not None:
            therapist = Therapist(user_id=user.id, **profile_fields(data.therapist))
            save_profile(session, therapist, data.therapist.service_ids)
    record_access(session, actor, f"admin.staff_created.{data.role}", None, "user", user.id)
    message = invitation(session, user)
    session.commit()
    return staff_member(session, user), message


def update_staff(
    session: Session, actor: Actor, user_id: uuid.UUID, data: StaffUpdate
) -> StaffMember:
    """Change le rôle, l'état ou la langue d'un membre du personnel.

    Un administrateur ne peut ni se rétrograder ni se désactiver, et le rôle de thérapeute ne
    se donne ni ne se retire ici (il porte un profil). Désactiver un compte ferme ses sessions."""
    user = locked_staff(session, user_id)
    if user.id == actor.user_id and (data.role != user.role or not data.is_active):
        raise OwnAccountError
    if data.role != user.role and "therapist" in (data.role, user.role):
        raise TherapistRoleError

    if data.role != user.role:
        # Le rôle est relu à chaque requête : le changement vaut dès la suivante.
        record_access(session, actor, f"admin.role_changed.{data.role}", None, "user", user.id)
        user.role = data.role
    if data.is_active != user.is_active:
        user.is_active = data.is_active
        if data.is_active:
            record_access(session, actor, "admin.account_reactivated", None, "user", user.id)
        else:
            revoke_access(session, user)
            record_access(session, actor, "admin.account_deactivated", None, "user", user.id)
    user.language = data.language

    therapist = therapist_of(session, user.id)
    if therapist is not None and data.therapist is not None:
        for field, value in profile_fields(data.therapist).items():
            setattr(therapist, field, value)
        save_profile(session, therapist, data.therapist.service_ids)
        record_access(session, actor, "admin.therapist_updated", None, "user", user.id)
    session.commit()
    return staff_member(session, user)


def resend_invitation(session: Session, actor: Actor, user_id: uuid.UUID) -> Email:
    """Nouveau lien pour choisir son mot de passe ; l'ancien ne vaut plus."""
    user = locked_staff(session, user_id)
    if not user.is_active:
        raise StaffNotFoundError
    message = invitation(session, user)
    record_access(session, actor, "admin.invitation_sent", None, "user", user.id)
    session.commit()
    return message


def invitation(session: Session, user: User) -> Email:
    """Courriel d'invitation : un lien pour choisir son mot de passe, valable
    INVITATION_LIFETIME.
    """
    token = create_link_token(session, user, "reset_password", lifetime=INVITATION_LIFETIME)
    return staff_invitation_email(user.email, user.language, token)


def revoke_access(session: Session, user: User) -> None:
    """Compte désactivé : toutes ses sessions et ses liens ne valent plus rien."""
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    cancel_links(session, user.id, "reset_password")
    cancel_links(session, user.id, "verify_email")


def profile_fields(data: TherapistProfileInput) -> dict:
    """Champs du profil de thérapeute à enregistrer, sans la liste des services."""
    return data.model_dump(exclude={"service_ids"})


def save_profile(session: Session, therapist: Therapist, service_ids: list[uuid.UUID]) -> None:
    """Enregistre le profil et remplace la liste des services offerts."""
    wanted = set(service_ids)
    found = set(session.scalars(select(Service.id).where(Service.id.in_(wanted))))
    if found != wanted:
        raise UnknownServiceError
    try:
        with session.begin_nested():
            session.add(therapist)
            session.flush()
    except IntegrityError as error:
        raise LicenceTakenError from error
    session.execute(delete(TherapistService).where(TherapistService.therapist_id == therapist.id))
    session.add_all(TherapistService(therapist_id=therapist.id, service_id=s) for s in wanted)
    session.flush()


def locked_staff(session: Session, user_id: uuid.UUID) -> User:
    """Compte du personnel verrouillé pour la mise à jour ; 404 pour un patient ou un compte
    inconnu.
    """
    user = session.scalar(
        select(User).where(User.id == user_id, User.role.in_(STAFF_ROLES)).with_for_update()
    )
    if user is None:
        raise StaffNotFoundError
    return user


def therapist_of(session: Session, user_id: uuid.UUID) -> Therapist | None:
    """Profil de thérapeute lié à ce compte, ou None."""
    return session.scalar(select(Therapist).where(Therapist.user_id == user_id))


def staff_member(session: Session, user: User) -> StaffMember:
    """Compte du personnel avec, pour un thérapeute, son profil, ses services et ses rendez-vous
    à venir.
    """
    therapist = therapist_of(session, user.id)
    profile, upcoming = None, 0
    if therapist is not None:
        services = session.scalars(
            select(TherapistService.service_id).where(TherapistService.therapist_id == therapist.id)
        ).all()
        profile = TherapistProfile.model_validate(
            {
                **{
                    f: getattr(therapist, f)
                    for f in TherapistProfile.model_fields
                    if f != "service_ids"
                },
                "service_ids": sorted(services, key=str),
            }
        )
        upcoming = session.scalar(
            select(func.count()).where(
                Appointment.therapist_id == therapist.id,
                Appointment.status.in_(ACTIVE_STATUSES),
                func.upper(Appointment.during) > func.now(),
            )
        )
    return StaffMember(
        id=user.id,
        email=user.email,
        role=user.role,
        language=user.language,
        is_active=user.is_active,
        activated=user.password_hash is not None,
        mfa_enabled=user.mfa_enabled_at is not None,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        upcoming_appointments=upcoming,
        therapist=profile,
    )
