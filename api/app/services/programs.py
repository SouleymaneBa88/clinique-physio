"""Programmes d'exercices : chiffrement des consignes personnelles."""

from app.core.encryption import decrypt, encrypt
from app.models import Program


def seal_notes(program: Program, notes: str | None) -> None:
    """Chiffre les consignes ; l'identifiant du programme doit déjà être connu."""
    program.notes_encrypted = encrypt(notes, notes_context(program)) if notes else None


def read_notes(program: Program) -> str | None:
    if program.notes_encrypted is None:
        return None
    return decrypt(program.notes_encrypted, notes_context(program))


def notes_context(program: Program) -> str:
    return f"programs.notes:{program.id}"
