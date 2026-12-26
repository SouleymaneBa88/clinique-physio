"""Profil du patient, dont le contact en cas d'urgence chiffré.

Utilisé par registration.py (inscription) et app/routers/therapist.py (dossier du patient).
"""

from app.core.encryption import decrypt, encrypt
from app.models import Patient
from app.schemas.auth import EmergencyContact


def encrypt_emergency_contact(patient: Patient, contact: EmergencyContact | None) -> bytes | None:
    """Contact d'urgence chiffré pour la base, ou None s'il n'y en a pas."""
    return encrypt(contact.model_dump_json(), contact_context(patient)) if contact else None


def read_emergency_contact(patient: Patient) -> EmergencyContact | None:
    """Déchiffre le contact en cas d'urgence du patient, s'il en a un."""
    value = patient.emergency_contact_encrypted
    if value is None:
        return None
    return EmergencyContact.model_validate_json(decrypt(value, contact_context(patient)))


def contact_context(patient: Patient) -> str:
    """Contexte de chiffrement du contact d'urgence : le lie à ce patient précis."""
    return f"patients.emergency_contact:{patient.id}"
