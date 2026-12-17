"""Notes cliniques : chiffrement du contenu SOAP (B-CLN-02)."""

from app.core.encryption import decrypt, encrypt
from app.models import ClinicalNote
from app.schemas.clinical import SoapContent


def seal(note: ClinicalNote, content: SoapContent) -> None:
    """Chiffre le contenu ; l'identifiant de la note doit déjà être connu."""
    note.content_encrypted = encrypt(content.model_dump_json(), note_context(note))


def read_content(note: ClinicalNote) -> SoapContent:
    return SoapContent.model_validate_json(decrypt(note.content_encrypted, note_context(note)))


def note_context(note: ClinicalNote) -> str:
    # Un contenu copié vers une autre note devient illisible.
    return f"clinical_notes.content:{note.id}"
