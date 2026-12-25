"""Route de santé : l'API répond et joint la base de données."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.health import HealthResponse
from app.services.health import is_database_available

router = APIRouter(tags=["Santé"])


@router.get(
    "/health",
    summary="État de l'API et de la base de données",
    responses={503: {"model": HealthResponse, "description": "Base de données injoignable"}},
)
def read_health(
    response: Response, session: Annotated[Session, Depends(get_session)]
) -> HealthResponse:
    """200 si l'API et la base répondent, 503 si la base est injoignable. Utilisée par Render et
    par web/src/components/ServiceStatus.jsx.
    """
    if is_database_available(session):
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="degraded", database="unavailable")
