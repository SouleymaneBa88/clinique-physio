"""Profil du patient, dont le contact en cas d'urgence chiffré."""

from app.core.encryption import decrypt, encrypt
from app.models import Patient
from app.schemas.auth import EmergencyContact


def encrypt_emergency_contact(patient: Patient, contact: EmergencyContact | None) -> bytes | None:
    return encrypt(contact.model_dump_json(), contact_context(patient)) if contact else None


def read_emergency_contact(patient: Patient) -> EmergencyContact | None:
    """Déchiffre le contact en cas d'urgence du patient, s'il en a un."""
    value = patient.emergency_contact_encrypted
    if value is None:
        return None
    return EmergencyContact.model_validate_json(decrypt(value, contact_context(patient)))


def contact_context(patient: Patient) -> str:
    return f"patients.emergency_contact:{patient.id}"
