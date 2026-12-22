"""Tous les modèles sont importés ici pour qu'Alembic connaisse leurs tables."""

from app.models.chat import ChatFeedback, ChatMessage, ChatSession
from app.models.clinical import ClinicalNote
from app.models.exercises import Exercise, ExerciseLog, Program, ProgramItem
from app.models.knowledge import DocumentChunk, KbDocument
from app.models.payments import Payment, PaymentEvent
from app.models.people import CareAssignment, Patient, Therapist
from app.models.privacy import AuditLog, Consent, Incident, PrivacyRequest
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
    "PrivacyRequest",
    "Appointment",
    "AppointmentStatusHistory",
    "AuditLog",
    "AuthSession",
    "AvailabilityException",
    "AvailabilityRule",
    "CareAssignment",
    "ChatFeedback",
    "ChatMessage",
    "ChatSession",
    "ClinicalNote",
    "DocumentChunk",
    "Consent",
    "Incident",
    "EmailToken",
    "Exercise",
    "ExerciseLog",
    "KbDocument",
    "Patient",
    "Payment",
    "PaymentEvent",
    "Program",
    "ProgramItem",
    "RefreshToken",
    "Room",
    "Service",
    "Therapist",
    "TherapistService",
    "User",
]
