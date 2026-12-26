"""Réponse de la route de santé."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Réponse de GET /health."""

    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
