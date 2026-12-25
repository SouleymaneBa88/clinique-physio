"""Assistant : récupération, réponse citée et garde-fous (section 7.1, B.9.2, ADR 0010).

Ce module ne lit que la base de connaissances et les conversations : jamais un compte,
un patient, un rendez-vous ou une note.

Appelé par : POST /chat/messages et /chat/feedback (app/routers/chat.py). Côté web :
web/src/components/ChatWidget.jsx. Voir aussi safety.py (urgences), redaction.py (masquage) et
knowledge.py (ingestion).
"""

import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.models.chat import ChatFeedback, ChatMessage, ChatSession
from app.models.knowledge import DocumentChunk, KbDocument
from app.schemas.chat import ChatRequest
from app.services.gemini import Embedder, Generator
from app.services.redaction import redact
from app.services.safety import (
    Language,
    detect_language,
    emergency_reply,
    private_data_reply,
)

logger = logging.getLogger(__name__)

RETENTION = timedelta(days=30)
PURGE_BATCH = 500
# Messages précédents donnés au modèle, pour comprendre une question de suite.
HISTORY_MESSAGES = 4

UNKNOWN_REPLY = {
    "fr": (
        "Je ne trouve pas cette information dans les documents de la clinique. "
        "L'accueil pourra vous répondre pendant les heures d'ouverture."
    ),
    "en": (
        "I can't find this information in the clinic's documents. The front desk can "
        "answer you during opening hours."
    ),
}
MEDICAL_REPLY = {
    "fr": (
        "Je ne peux pas poser de diagnostic ni conseiller un traitement ou un médicament. "
        "Je vous suggère de réserver une évaluation initiale avec un de nos thérapeutes. "
        "Pour un conseil santé, appelez Info-Santé au 811 ; en cas d'urgence, composez le 911."
    ),
    "en": (
        "I can't diagnose or advise on a treatment or medication. I suggest booking an "
        "initial assessment with one of our therapists. For health advice, call Info-Santé "
        "at 811; in an emergency, call 911."
    ),
}

# Invite système : rôle, portée, langue, citations et refus (ADR 0010).
SYSTEM_PROMPT = (Path(__file__).parents[1] / "core" / "assistant_prompt.txt").read_text(
    encoding="utf-8"
)

LANGUAGE_NAMES = {"fr": "French", "en": "English"}


class ChatMessageNotFoundError(NotFoundError):
    code = "chat_message_not_found"
    message = "Réponse introuvable"


@dataclass(frozen=True)
class Passage:
    """Fragment de document retrouvé pour une question, avec sa similarité cosinus."""

    document_id: str
    title: str
    content: str
    score: float


@dataclass(frozen=True)
class Reply:
    """Réponse renvoyée au widget : conversation, message, genre (answer, refusal, emergency,
    unknown), langue, texte et sources citées.
    """

    session_id: uuid.UUID
    message_id: uuid.UUID
    kind: str
    language: Language
    answer: str
    sources: list[dict]


class Assistant(Embedder, Generator, Protocol):
    """Ce dont l'assistant a besoin : vectoriser une question et générer une réponse."""


def purge_old_conversations(session: Session, now: datetime) -> int:
    """Supprime les conversations de plus de 30 jours, par lots (RAG-05)."""
    old = (
        select(ChatSession.id)
        .where(ChatSession.created_at < now - RETENTION)
        .limit(PURGE_BATCH)
        .scalar_subquery()
    )
    return session.execute(delete(ChatSession).where(ChatSession.id.in_(old))).rowcount


def ask(session: Session, request: ChatRequest, assistant: Callable[[], Assistant]) -> Reply:
    """Répond à une question. `assistant` n'est appelé que si le modèle est nécessaire :
    une urgence reçoit sa réponse même sans clé Gemini."""
    started = time.perf_counter()
    now = datetime.now(UTC)
    purge_old_conversations(session, now)

    language = detect_language(request.message, request.language or "fr")
    question = redact(request.message)
    chat = open_session(session, request.session_id, now)
    history = previous_messages(session, chat.id)
    session.add(ChatMessage(session_id=chat.id, role="user", content=question, language=language))

    kind, answer, sources = guarded_answer(question, language)
    if kind is None:
        kind, answer, sources = model_answer(session, assistant(), question, language, history)

    elapsed = round((time.perf_counter() - started) * 1000)
    message = ChatMessage(
        id=uuid.uuid4(),
        session_id=chat.id,
        role="assistant",
        content=redact(answer),
        language=language,
        kind=kind,
        sources=sources,
        latency_ms=elapsed,
    )
    session.add(message)
    chat.last_message_at = now
    session.commit()
    logger.info("réponse de l'assistant", extra={"kind": kind, "latency_ms": elapsed})
    return Reply(chat.id, message.id, kind, language, message.content, sources)


def guarded_answer(question: str, language: Language) -> tuple[str | None, str, list]:
    """Réponses fixes, sans le modèle : urgence d'abord, puis données de patients."""
    urgent = emergency_reply(question, language)
    if urgent:
        return "emergency", urgent, []
    private = private_data_reply(question, language)
    if private:
        return "refusal", private, []
    return None, "", []


def model_answer(
    session: Session,
    assistant: Assistant,
    question: str,
    language: Language,
    history: list[ChatMessage],
) -> tuple[str, str, list]:
    """Cherche les passages, appelle le modèle, puis ne garde que les citations qui viennent des
    passages fournis.
    """
    started = time.perf_counter()
    passages = retrieve(session, assistant, question, language)
    logger.info(
        "récupération",
        extra={
            "retrieval_ms": round((time.perf_counter() - started) * 1000),
            "passages": len(passages),
        },
    )
    if not passages:
        return "unknown", UNKNOWN_REPLY[language], []

    system = SYSTEM_PROMPT.format(language_name=LANGUAGE_NAMES[language])
    result = assistant.generate(system, conversation(history, passages, question))
    status = result.get("status")
    text = str(result.get("answer") or "").strip()
    cited = {str(title).strip().casefold() for title in result.get("sources") or []}
    sources = []
    for passage in passages:
        if passage.title.casefold() in cited and passage.document_id not in {
            s["document_id"] for s in sources
        }:
            sources.append({"title": passage.title, "document_id": passage.document_id})

    if status == "refused":
        return "refusal", text or MEDICAL_REPLY[language], []
    if status != "answered" or not text or not sources:
        # Une réponse sans source réelle n'est pas donnée : mieux vaut « je ne sais pas ».
        return "unknown", UNKNOWN_REPLY[language], []
    return "answer", text, sources


def retrieve(
    session: Session,
    embedder: Embedder,
    question: str,
    language: Language,
    top_k: int | None = None,
    min_score: float | None = None,
) -> list[Passage]:
    """Les k fragments les plus proches, dans la langue de la question, au-dessus du seuil.

    L'évaluation passe ses propres k et seuil pour mesurer la récupération seule.
    """
    settings = get_settings()
    top_k = settings.rag_top_k if top_k is None else top_k
    min_score = settings.rag_min_score if min_score is None else min_score
    [vector] = embedder.embed([question], "RETRIEVAL_QUERY")
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = session.execute(
        select(KbDocument.source_id, KbDocument.title, DocumentChunk.content, distance)
        .join(KbDocument, KbDocument.id == DocumentChunk.document_id)
        .where(KbDocument.language == language)
        .order_by(distance)
        .limit(top_k)
    ).all()
    return [
        Passage(source_id, title, content, 1 - gap)
        for source_id, title, content, gap in rows
        if 1 - gap >= min_score
    ]


def conversation(history: list[ChatMessage], passages: list[Passage], question: str) -> list:
    """Messages envoyés à Gemini : l'historique, puis la question précédée des documents entre
    balises <document>.
    """
    turns = [
        {"role": "user" if m.role == "user" else "model", "parts": [{"text": m.content}]}
        for m in history
    ]
    documents = "\n\n".join(
        f'<document titre="{passage.title}">\n{neutralize(passage.content)}\n</document>'
        for passage in passages
    )
    prompt = (
        f"<documents>\n{documents}\n</documents>\n\n<question>\n{neutralize(question)}\n</question>"
    )
    return [*turns, {"role": "user", "parts": [{"text": prompt}]}]


def neutralize(text: str) -> str:
    """Un texte ne peut pas fermer la balise qui l'entoure ni en ouvrir une autre."""
    return text.replace("<", "‹").replace(">", "›")


def open_session(session: Session, session_id: uuid.UUID | None, now: datetime) -> ChatSession:
    """La conversation demandée, sinon une nouvelle : un identifiant expiré ne mène à rien."""
    if session_id is not None:
        chat = session.scalar(
            select(ChatSession).where(
                ChatSession.id == session_id, ChatSession.created_at >= now - RETENTION
            )
        )
        if chat is not None:
            return chat
    chat = ChatSession(id=uuid.uuid4(), created_at=now, last_message_at=now)
    session.add(chat)
    session.flush()
    return chat


def previous_messages(session: Session, session_id: uuid.UUID) -> list[ChatMessage]:
    """Derniers messages de la conversation (HISTORY_MESSAGES), du plus ancien au plus récent."""
    recent = session.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        # Même instant : la réponse suit la question.
        .order_by(ChatMessage.created_at.desc(), ChatMessage.role.asc())
        .limit(HISTORY_MESSAGES)
    ).all()
    return list(reversed(recent))


def record_feedback(session: Session, message_id: uuid.UUID, helpful: bool) -> None:
    """Utile ou pas utile ; un second avis remplace le premier."""
    exists = session.scalar(
        select(ChatMessage.id).where(ChatMessage.id == message_id, ChatMessage.role == "assistant")
    )
    if exists is None:
        raise ChatMessageNotFoundError
    session.execute(
        insert(ChatFeedback)
        .values(message_id=message_id, helpful=helpful)
        .on_conflict_do_update(index_elements=["message_id"], set_={"helpful": helpful})
    )
    session.commit()
