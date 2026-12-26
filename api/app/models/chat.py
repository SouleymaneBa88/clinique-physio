"""Conversations avec l'assistant (RAG-05, ADR 0010).

Aucun lien avec un compte ni un patient. Le texte est masqué avant d'être enregistré,
et la conversation est supprimée 30 jours après son début.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, UuidPk

CHAT_ROLES = ("user", "assistant")
# Réponse : appuyée sur des sources, « je ne sais pas », refus ou urgence.
ANSWER_KINDS = ("answer", "unknown", "refusal", "emergency")


class ChatSession(Base):
    """Conversation anonyme avec l'assistant : aucun lien avec un compte. Supprimée 30 jours
    après sa création.
    """

    __tablename__ = "chat_sessions"

    id: Mapped[UuidPk]
    created_at: Mapped[CreatedAt]
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ChatMessage(Base):
    """Question (user) ou réponse (assistant), enregistrée après masquage. kind dit le genre de
    réponse : answer, unknown, refusal ou emergency.
    """

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        CheckConstraint(
            "kind IS NULL OR kind IN ('answer', 'unknown', 'refusal', 'emergency')", name="kind"
        ),
        CheckConstraint("language IN ('fr', 'en')", name="language"),
    )

    id: Mapped[UuidPk]
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(Text)
    # Déjà masqué : jamais le texte d'origine.
    content: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text)
    sources: Mapped[list | None] = mapped_column(JSONB)
    latency_ms: Mapped[int | None]
    created_at: Mapped[CreatedAt]


class ChatFeedback(Base):
    """Avis « utile / pas utile » sur une réponse, un seul par message."""

    __tablename__ = "chat_feedback"

    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"), primary_key=True
    )
    helpful: Mapped[bool]
    created_at: Mapped[CreatedAt]
