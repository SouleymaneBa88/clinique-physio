"""Notes cliniques SOAP."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.availability import ClinicDatetime
from app.schemas.fields import StrictModel

# Assez pour une séance détaillée, sans laisser grossir la base sans limite.
SoapPart = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10_000)]


class SoapContent(StrictModel):
    """Note de séance : Subjectif, Objectif, Analyse, Plan."""

    subjective: SoapPart
    objective: SoapPart
    assessment: SoapPart
    plan: SoapPart

    @model_validator(mode="after")
    def not_empty(self) -> Self:
        """Exige au moins une des quatre parties de la note SOAP."""
        if not any((self.subjective, self.objective, self.assessment, self.plan)):
            raise ValueError("Au moins une partie de la note doit être remplie")
        return self


class NoteRequest(StrictModel):
    """Corps de POST /therapist/appointments/{id}/notes ; sign signe la note dès l'écriture."""

    content: SoapContent
    sign: bool = Field(default=False, description="Signer tout de suite : la note ne change plus")


class NoteUpdate(StrictModel):
    """Corps de PUT /therapist/notes/{id} : nouveau contenu d'un brouillon."""

    content: SoapContent


class NoteSummary(BaseModel):
    """Version d'une note, sans son contenu."""

    id: uuid.UUID
    appointment_id: uuid.UUID
    version: int
    amends_note_id: uuid.UUID | None
    therapist_id: uuid.UUID
    therapist_name: str
    signed_at: ClinicDatetime | None
    created_at: datetime


class Note(NoteSummary):
    """Note complète, contenu SOAP déchiffré compris."""

    content: SoapContent
