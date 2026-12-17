"""Tous les modèles sont importés ici pour qu'Alembic connaisse leurs tables."""

from app.models.clinical import ClinicalNote
from app.models.exercises import Exercise, ExerciseLog, Program, ProgramItem
from app.models.people import CareAssignment, Patient, Therapist
from app.models.privacy import AuditLog, Consent
from app.models.schedule import (
    Appointment,
    AppointmentStatusHistory,
    AvailabilityException,
    AvailabilityRule,
    Room,
    Service,
    TherapistService,
)
from app.models.session import AuthSession, EmailToken, RefreshToken
from app.models.user import User

__all__ = [
    "Appointment",
    "AppointmentStatusHistory",
    "AuditLog",
    "AuthSession",
    "AvailabilityException",
    "AvailabilityRule",
    "CareAssignment",
    "ClinicalNote",
    "Consent",
    "EmailToken",
    "Exercise",
    "ExerciseLog",
    "Patient",
    "Program",
    "ProgramItem",
    "RefreshToken",
    "Room",
    "Service",
    "Therapist",
    "TherapistService",
    "User",
]
