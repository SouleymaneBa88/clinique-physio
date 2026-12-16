"""Tous les modèles sont importés ici pour qu'Alembic connaisse leurs tables."""

from app.models.people import CareAssignment, Patient, Therapist
from app.models.privacy import AuditLog, Consent
from app.models.session import AuthSession, EmailToken, RefreshToken
from app.models.user import User

__all__ = [
    "AuditLog",
    "AuthSession",
    "CareAssignment",
    "Consent",
    "EmailToken",
    "Patient",
    "RefreshToken",
    "Therapist",
    "User",
]
