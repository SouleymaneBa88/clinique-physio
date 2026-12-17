import uuid

from fastapi import APIRouter, Depends, status

from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.services import care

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
