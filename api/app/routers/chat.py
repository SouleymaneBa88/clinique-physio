"""Routes de l'assistant (/chat) : poser une question et noter la réponse.

Fonctionnalités : RAG-02, RAG-03 et RAG-05. Côté web : web/src/components/ChatWidget.jsx. Logique :
app/services/assistant.py (voir l'ADR 0010).
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.rate_limit import RateLimit
from app.routers.dependencies import DbSession
from app.schemas.chat import ChatReply, ChatRequest, ChatSource, FeedbackRequest
from app.services import assistant
from app.services.gemini import get_gemini
from app.services.safety import NOTICE

# Chaque question coûte un appel au fournisseur : on limite les envois en boucle.
CHAT_LIMIT = RateLimit("chat", "10/minute", "300/minute")
FEEDBACK_LIMIT = RateLimit("chat-feedback", "30/minute", "600/minute")

router = APIRouter(prefix="/chat", tags=["Assistant"])


def get_assistant() -> Callable[[], assistant.Assistant]:
    """Le client n'est créé qu'au besoin : sans clé, une urgence reçoit quand même sa réponse."""
    return get_gemini


AssistantFactory = Annotated[Callable[[], assistant.Assistant], Depends(get_assistant)]


@router.post(
    "/messages", summary="Poser une question à l'assistant", dependencies=[Depends(CHAT_LIMIT)]
)
def ask(request: ChatRequest, session: DbSession, factory: AssistantFactory) -> ChatReply:
    """Réponse tirée des documents de la clinique, avec leurs titres ; « je ne sais pas »
    sinon. Aucun accès aux dossiers. Une urgence reçoit d'abord le 911.

    Le message est masqué (noms, téléphones, courriels, assurance maladie) avant l'envoi
    au modèle et avant l'enregistrement ; la conversation est supprimée après 30 jours.
    503 `assistant_unavailable` si le fournisseur ne répond pas.
    """
    reply = assistant.ask(session, request, factory)
    return ChatReply(
        session_id=reply.session_id,
        message_id=reply.message_id,
        kind=reply.kind,
        language=reply.language,
        answer=reply.answer,
        sources=[ChatSource(**source) for source in reply.sources],
        notice=NOTICE[reply.language],
    )


@router.post(
    "/feedback",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Noter une réponse de l'assistant",
    dependencies=[Depends(FEEDBACK_LIMIT)],
)
def feedback(request: FeedbackRequest, session: DbSession) -> None:
    """Utile ou pas utile. Un second avis sur la même réponse remplace le premier."""
    assistant.record_feedback(session, request.message_id, request.helpful)
