"""Questions à l'assistant, réponses citées et avis."""

import uuid
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.schemas.fields import StrictModel
from app.schemas.programs import check_multiline_text

Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(check_multiline_text),
]


class ChatRequest(StrictModel):
    session_id: uuid.UUID | None = Field(
        default=None, description="Vide : nouvelle conversation, conservée 30 jours"
    )
    message: Question
    language: Literal["fr", "en"] | None = Field(
        default=None, description="Langue de l'interface, si celle du message est incertaine"
    )


class ChatSource(BaseModel):
    title: str
    document_id: str = Field(description="Identifiant du document dans rag/sources")


class ChatReply(BaseModel):
    session_id: uuid.UUID
    message_id: uuid.UUID = Field(description="À renvoyer avec la rétroaction")
    kind: Literal["answer", "unknown", "refusal", "emergency"]
    language: Literal["fr", "en"]
    answer: str
    sources: list[ChatSource]
    notice: str = Field(description="Rappel : assistant automatisé (Loi 25)")


class FeedbackRequest(StrictModel):
    message_id: uuid.UUID
    helpful: bool
