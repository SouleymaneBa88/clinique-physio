"""Routes de l'administration (/admin) : services, salles, personnel, rapports, journal
d'audit, vie privée, incidents et base de connaissances.

Fonctionnalités : B-ADM-01 à B-ADM-06. Côté web : web/src/pages/admin/* et les fonctions de
web/src/api/admin.js, reports.js, privacy.js et knowledge.js. Chaque route exige le rôle admin et
une session validée par la MFA ; la logique vit dans app/services (admin, reports, privacy,
incidents, knowledge_admin, care).
"""

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.core.clinic_time import clinic_today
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
from app.schemas.fields import IsoDate
from app.schemas.knowledge import KnowledgeDocument, KnowledgeOverview, KnowledgeUpload
from app.schemas.pages import Page, Paging
from app.schemas.privacy import (
    AdminPrivacyRequest,
    IncidentEntry,
    IncidentInput,
    PrivacyDecision,
)
from app.schemas.reports import ActivityReport, AuditActions, AuditEntry, UnusualAccess
from app.services import admin, care, incidents, knowledge_admin, privacy, reports
from app.services.gemini import Embedder, get_gemini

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
    """Confie un patient à un thérapeute (relation de soins) : le thérapeute peut ensuite ouvrir
    son dossier.
    """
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
    """Tous les services, désactivés compris, pour la page Services de l'administration."""
    return admin.list_services(session)


@router.post("/services", status_code=status.HTTP_201_CREATED, summary="Créer un service")
def create_service(data: ServiceInput, session: DbSession, actor: CurrentActor) -> AdminService:
    """Crée un service ; le dépôt ne peut pas dépasser le prix."""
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
    """Toutes les salles, désactivées comprises."""
    return admin.list_rooms(session)


@router.post("/rooms", status_code=status.HTTP_201_CREATED, summary="Créer une salle")
def create_room(data: RoomInput, session: DbSession, actor: CurrentActor) -> AdminRoom:
    """409 `room_name_taken` si le nom existe déjà."""
    return admin.create_room(session, actor, data)


@router.put("/rooms/{room_id}", summary="Renommer, désactiver ou réactiver une salle")
def update_room(
    room_id: uuid.UUID, data: RoomInput, session: DbSession, actor: CurrentActor
) -> AdminRoom:
    """Renomme, désactive ou réactive une salle."""
    return admin.update_room(session, actor, room_id, data)


@router.delete("/rooms/{room_id}", summary="Supprimer une salle, ou la désactiver")
def remove_room(room_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> Removal:
    """Une salle déjà réservée est désactivée, jamais supprimée."""
    return Removal(outcome=admin.remove_room(session, actor, room_id))


# Personnel et rôles (B-ADM-01)


@router.get("/staff", summary="Lister les comptes du personnel")
def list_staff(session: DbSession) -> list[StaffMember]:
    """Comptes du personnel (thérapeutes, accueil, administrateurs) avec leur état."""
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
    """Renvoie le courriel d'invitation d'un membre du personnel qui n'a pas encore choisi son
    mot de passe.
    """
    tasks.add_task(send, admin.resend_invitation(session, actor, user_id))


# Tableau de bord : rapports (B-ADM-02) et journal d'audit (B-ADM-03)

From = Annotated[IsoDate | None, Query(alias="from", description="Premier jour, inclus")]
To = Annotated[IsoDate | None, Query(alias="to", description="Dernier jour, inclus")]


@router.get("/reports/{report}", summary="Lire un rapport d'activité")
def read_report(
    report: Literal["activity"],
    session: DbSession,
    actor: CurrentActor,
    from_day: From = None,
    to_day: To = None,
) -> ActivityReport:
    """Rendez-vous par semaine, occupation par thérapeute, annulations, absences et revenus.

    Données agrégées, sans nom de patient. Sans période : les 8 dernières semaines, celle-ci
    comprise. Au plus un an (422 `invalid_period`).
    """
    today = clinic_today()
    end = to_day or reports.monday(today) + timedelta(days=6)
    start = from_day or reports.monday(today) - timedelta(weeks=7)
    return reports.activity_report(session, actor, start, end)


@router.get("/audit", summary="Consulter le journal d'audit")
def read_audit(
    session: DbSession,
    actor: CurrentActor,
    page: Paging,
    from_day: From = None,
    to_day: To = None,
    actor_id: Annotated[uuid.UUID | None, Query(description="Auteur de l'action")] = None,
    patient_id: Annotated[uuid.UUID | None, Query(description="Dossier concerné")] = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
) -> Page[AuditEntry]:
    """Lecture seule, sans contenu clinique ; les plus récentes d'abord. Sans période : les 7
    derniers jours. `unusual` marque les lignes d'un accès inhabituel. Cette consultation
    est elle-même journalisée."""
    start, end = reports.default_audit_period(clinic_today())
    filters = reports.AuditFilters(
        start=from_day or start,
        end=to_day or end,
        actor_id=actor_id,
        patient_id=patient_id,
        action=action,
    )
    items, total = reports.read_audit(session, actor, filters, page.limit, page.offset)
    return Page[AuditEntry](items=items, total=total, **page.model_dump())


@router.get("/audit/alerts", summary="Repérer les accès inhabituels")
def read_alerts(
    session: DbSession, from_day: From = None, to_day: To = None
) -> list[UnusualAccess]:
    """Un membre du personnel qui ouvre au moins 20 dossiers différents en 15 minutes."""
    start, end = reports.default_audit_period(clinic_today())
    return reports.unusual_access(session, from_day or start, to_day or end)


@router.get("/audit/actions", summary="Lister les actions présentes dans le journal")
def read_actions(session: DbSession) -> AuditActions:
    """Noms des actions présentes dans le journal d'audit, pour le filtre de la page Journal."""
    return AuditActions(actions=reports.audit_actions(session))


# Vie privée (B-ADM-04) et registre des incidents (B-ADM-05), Loi 25


@router.get("/privacy-requests", summary="Lister les demandes liées à la vie privée")
def list_privacy_requests(
    session: DbSession,
    state: Annotated[
        Literal["open", "closed", "all"], Query(description="À traiter, terminées ou toutes")
    ] = "open",
) -> list[AdminPrivacyRequest]:
    """Les demandes ouvertes d'abord, par échéance (30 jours après la demande). `overdue`
    signale une demande en retard."""
    return privacy.list_requests(session, state)


@router.post(
    "/privacy-requests/{request_id}/decision", summary="Traiter une demande liée à la vie privée"
)
def decide_privacy_request(
    request_id: uuid.UUID,
    data: PrivacyDecision,
    session: DbSession,
    actor: CurrentActor,
    send: Sender,
    tasks: BackgroundTasks,
) -> AdminPrivacyRequest:
    """`in_progress` : prise en charge. `completed` : accès (export prêt pour le patient),
    rectification (réponse obligatoire) ou suppression (compte fermé, coordonnées effacées,
    dossier clinique et paiements conservés avec justification ; 409 `upcoming_appointments`
    s'il reste des rendez-vous). `refused` : réponse obligatoire. Le patient reçoit un courriel.
    """
    view, message = privacy.decide(session, actor, request_id, data)
    if message:
        tasks.add_task(send, message)
    return view


@router.get("/incidents", summary="Lire le registre des incidents")
def list_incidents(session: DbSession) -> list[IncidentEntry]:
    """Du plus récemment découvert au plus ancien. Le registre ne se vide jamais."""
    return incidents.list_incidents(session)


@router.post("/incidents", status_code=status.HTTP_201_CREATED, summary="Consigner un incident")
def create_incident(data: IncidentInput, session: DbSession, actor: CurrentActor) -> IncidentEntry:
    """Date, découverte, description, renseignements touchés, risque, mesures et avis."""
    return incidents.create_incident(session, actor, data)


@router.put("/incidents/{incident_id}", summary="Compléter un incident du registre")
def update_incident(
    incident_id: uuid.UUID, data: IncidentInput, session: DbSession, actor: CurrentActor
) -> IncidentEntry:
    """Complète une entrée du registre des incidents ; une entrée n'est jamais supprimée."""
    return incidents.update_incident(session, actor, incident_id, data)


# Base de connaissances de l'assistant (B-ADM-06)


def get_embedder() -> Callable[[], Embedder]:
    """Créé au besoin : lister les documents ne demande pas la clé Gemini."""
    return get_gemini


EmbedderFactory = Annotated[Callable[[], Embedder], Depends(get_embedder)]


@router.get("/knowledge", summary="Lister les documents de l'assistant et les avis reçus")
def list_knowledge(session: DbSession) -> KnowledgeOverview:
    """Documents du dépôt (rag/sources, en lecture seule) et documents téléversés, avec
    leurs fragments, et les réponses utiles ou non des 30 derniers jours, en tout et par
    document cité."""
    return knowledge_admin.overview(session)


@router.post("/knowledge", status_code=status.HTTP_201_CREATED, summary="Téléverser un document")
def add_knowledge(
    data: KnowledgeUpload, session: DbSession, actor: CurrentActor, factory: EmbedderFactory
) -> KnowledgeDocument:
    """Fichier .md ou .txt, de 200 à 100 000 caractères, sans donnée de patient : un numéro
    d'assurance maladie le fait refuser (422 `patient_data_in_document`). Le document est
    indexé tout de suite ; 503 `assistant_unavailable` si Gemini ne répond pas, et rien
    n'est enregistré."""
    return knowledge_admin.add_document(session, actor, factory(), data)


@router.put("/knowledge/{document_id}", summary="Remplacer un document téléversé")
def replace_knowledge(
    document_id: uuid.UUID,
    data: KnowledgeUpload,
    session: DbSession,
    actor: CurrentActor,
    factory: EmbedderFactory,
) -> KnowledgeDocument:
    """Nouvelle version, réindexée. 409 `repository_document` pour un document du dépôt."""
    return knowledge_admin.replace_document(session, actor, factory(), document_id, data)


@router.delete(
    "/knowledge/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un document téléversé",
)
def remove_knowledge(document_id: uuid.UUID, session: DbSession, actor: CurrentActor) -> None:
    """L'agent cesse aussitôt de le citer. 409 `repository_document` pour un document du dépôt."""
    knowledge_admin.remove_document(session, actor, document_id)
