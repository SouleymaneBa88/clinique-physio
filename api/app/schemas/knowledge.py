"""Base de connaissances de l'assistant, vue de l'administration (B-ADM-06)."""

import re
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.schemas.fields import StrictModel
from app.schemas.privacy import text

# Rubriques des documents ; chaque langue a son propre libellé dans rag/sources.
CategoryKey = Literal["general", "policies", "services", "faq", "insurance"]
CATEGORY_NAMES = {
    "fr": {
        "general": "information-generale",
        "policies": "politiques",
        "services": "services",
        "faq": "faq",
        "insurance": "assurances",
    },
    "en": {
        "general": "general-information",
        "policies": "policies",
        "services": "services",
        "faq": "faq",
        "insurance": "insurance",
    },
}
# Une vingtaine de pages : bien plus que le plus long document de la clinique.
MAX_CHARACTERS = 100_000
MIN_CHARACTERS = 200
FILENAME = re.compile(r"[^/\\\x00]{1,120}\.(md|markdown|txt)", re.IGNORECASE)


def check_filename(value: str) -> str:
    """N'accepte que des fichiers texte .md ou .txt."""
    if not FILENAME.fullmatch(value):
        raise ValueError("Seuls les fichiers texte .md ou .txt sont acceptés")
    return value


class KnowledgeUpload(StrictModel):
    """Le navigateur lit le fichier et en envoie le texte : aucun binaire n'est accepté."""

    title: text(200, 3)
    language: Literal["fr", "en"]
    category: CategoryKey
    filename: Annotated[str, AfterValidator(check_filename)] = Field(
        description="Nom du fichier d'origine, .md ou .txt"
    )
    content: text(MAX_CHARACTERS, MIN_CHARACTERS) = Field(
        description="Texte du fichier, en Markdown ou en texte brut, encodé en UTF-8"
    )
    no_patient_data: Literal[True] = Field(
        description="L'administrateur atteste que le document ne contient aucune donnée de patient"
    )


class KnowledgeDocument(BaseModel):
    """Document de l'assistant vu par l'administration : du dépôt (lecture seule) ou téléversé."""

    id: uuid.UUID
    source_id: str
    title: str
    language: Literal["fr", "en"]
    category: str
    version: str
    published_on: date
    updated_at: datetime
    origin: Literal["repository", "admin"] = Field(
        description="repository : rag/sources, géré dans Git ; admin : téléversé ici"
    )
    filename: str | None
    uploaded_by_email: str | None
    chunks: int
    words: int
    citations: int = Field(description="Réponses qui l'ont cité, sur les 30 derniers jours")
    helpful: int
    unhelpful: int


class FeedbackSummary(BaseModel):
    """Avis des utilisateurs sur les réponses de l'assistant, sur une période."""

    days: int
    answers: int = Field(description="Réponses de l'assistant sur la période")
    unknown: int = Field(description="Réponses « je ne sais pas »")
    helpful: int
    unhelpful: int


class KnowledgeOverview(BaseModel):
    """Réponse de GET /admin/knowledge : documents et avis."""

    documents: list[KnowledgeDocument]
    feedback: FeedbackSummary
