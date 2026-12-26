"""Documents de l'assistant gérés depuis l'administration (B-ADM-06).

Les documents de rag/sources restent gérés dans Git : ils sont seulement affichés ici.
Un document téléversé est vérifié (texte .md ou .txt, taille, aucun numéro d'assurance
maladie), découpé et vectorisé comme les autres, puis utilisé tout de suite par l'agent.

Appelé par : app/routers/admin.py (/admin/knowledge). Côté web :
web/src/pages/admin/KnowledgePage.jsx et web/src/api/knowledge.js.
"""

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_today
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import DocumentChunk, KbDocument, User
from app.schemas.knowledge import (
    CATEGORY_NAMES,
    FeedbackSummary,
    KnowledgeDocument,
    KnowledgeOverview,
    KnowledgeUpload,
)
from app.services.assistant import RETENTION
from app.services.audit import Actor, record_access
from app.services.gemini import Embedder
from app.services.knowledge import TOKENS_PER_WORD, admin_source, index
from app.services.redaction import HEALTH_CARD

FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


class KnowledgeDocumentNotFoundError(NotFoundError):
    code = "knowledge_document_not_found"
    message = "Document introuvable"


class RepositoryDocumentError(ConflictError):
    code = "repository_document"
    message = "Ce document vient du dépôt : il se modifie dans rag/sources"


class KnowledgeDocumentExistsError(ConflictError):
    code = "knowledge_document_exists"
    message = "Un document porte déjà ce titre dans cette langue"


class PatientDataError(AppError):
    status_code = 422
    code = "patient_data_in_document"
    message = "Le document semble contenir un numéro d'assurance maladie"


def overview(session: Session) -> KnowledgeOverview:
    """Tous les documents, avec leurs fragments, et les avis des 30 derniers jours,
    en tout et par document cité."""
    since = datetime.now(UTC) - RETENTION
    chunks = {
        document_id: (count, tokens)
        for document_id, count, tokens in session.execute(
            select(
                DocumentChunk.document_id, func.count(), func.sum(DocumentChunk.tokens)
            ).group_by(DocumentChunk.document_id)
        )
    }
    # Chaque réponse garde les documents qu'elle cite ; l'avis s'y rattache.
    cited = {
        row.source_id: row
        for row in session.execute(
            text(
                """
                SELECT source ->> 'document_id' AS source_id,
                       count(*) AS citations,
                       count(*) FILTER (WHERE f.helpful) AS helpful,
                       count(*) FILTER (WHERE NOT f.helpful) AS unhelpful
                FROM chat_messages m
                CROSS JOIN LATERAL jsonb_array_elements(coalesce(m.sources, '[]'::jsonb)) source
                LEFT JOIN chat_feedback f ON f.message_id = m.id
                WHERE m.role = 'assistant' AND m.created_at >= :since
                GROUP BY 1
                """
            ),
            {"since": since},
        )
    }
    rows = session.execute(
        select(KbDocument, User.email)
        .outerjoin(User, User.id == KbDocument.uploaded_by)
        .order_by(KbDocument.origin.desc(), KbDocument.language, KbDocument.title)
    ).all()
    documents = []
    for document, email in rows:
        count, tokens = chunks.get(document.id, (0, 0))
        stats = cited.get(document.source_id)
        documents.append(
            KnowledgeDocument(
                id=document.id,
                source_id=document.source_id,
                title=document.title,
                language=document.language,
                category=document.category,
                version=document.version,
                published_on=document.published_on,
                updated_at=document.updated_at,
                origin=document.origin,
                filename=document.filename,
                uploaded_by_email=email,
                chunks=count,
                words=words(document, tokens),
                citations=stats.citations if stats else 0,
                helpful=stats.helpful if stats else 0,
                unhelpful=stats.unhelpful if stats else 0,
            )
        )
    return KnowledgeOverview(documents=documents, feedback=feedback(session, since))


def words(document: KbDocument, tokens: int) -> int:
    """Exact pour un document téléversé ; estimé d'après les fragments pour les autres."""
    return len(document.body.split()) if document.body else round(tokens / TOKENS_PER_WORD)


def feedback(session: Session, since: datetime) -> FeedbackSummary:
    """Avis reçus depuis cette date : réponses données, « je ne sais pas », utiles et pas utiles."""
    row = session.execute(
        text(
            """
            SELECT count(*) AS answers,
                   count(*) FILTER (WHERE m.kind = 'unknown') AS unknown,
                   count(*) FILTER (WHERE f.helpful) AS helpful,
                   count(*) FILTER (WHERE NOT f.helpful) AS unhelpful
            FROM chat_messages m
            LEFT JOIN chat_feedback f ON f.message_id = m.id
            WHERE m.role = 'assistant' AND m.created_at >= :since
            """
        ),
        {"since": since},
    ).one()
    return FeedbackSummary(
        days=RETENTION.days,
        answers=row.answers,
        unknown=row.unknown,
        helpful=row.helpful,
        unhelpful=row.unhelpful,
    )


def clean_body(content: str) -> str:
    """Le texte sans l'en-tête de métadonnées éventuel : le formulaire fait foi."""
    body = FRONT_MATTER.sub("", content.replace("\r\n", "\n"), count=1).strip()
    if HEALTH_CARD.search(body):
        raise PatientDataError
    return body


def check_unique(session: Session, data: KnowledgeUpload, document_id: uuid.UUID | None = None):
    """Refuse un titre déjà pris dans la même langue (409)."""
    query = select(KbDocument.id).where(
        func.lower(KbDocument.title) == data.title.lower(), KbDocument.language == data.language
    )
    if document_id is not None:
        query = query.where(KbDocument.id != document_id)
    if session.scalar(query) is not None:
        raise KnowledgeDocumentExistsError


def fill(document: KbDocument, data: KnowledgeUpload, body: str, actor: Actor) -> None:
    """Copie les champs téléversés dans le document, avec l'auteur et la date du jour."""
    document.title = data.title
    document.language = data.language
    document.category = CATEGORY_NAMES[data.language][data.category]
    document.filename = data.filename
    document.body = body
    document.uploaded_by = actor.user_id
    document.published_on = clinic_today()


def add_document(
    session: Session, actor: Actor, embedder: Embedder, data: KnowledgeUpload
) -> KnowledgeDocument:
    """Vérifie, découpe et indexe un document téléversé ; l'agent s'en sert aussitôt.

    Les vecteurs sont demandés avant toute écriture : si Gemini ne répond pas, rien
    n'est enregistré."""
    body = clean_body(data.content)
    check_unique(session, data)
    document = KbDocument(
        source_id=f"televerse-{uuid.uuid4().hex[:12]}-{data.language}",
        origin="admin",
        version="1",
    )
    fill(document, data, body, actor)
    index(session, embedder, document, admin_source(document))
    record_access(session, actor, "admin.knowledge_added", None, "kb_document", document.id)
    session.commit()
    return find(session, document.id)


def replace_document(
    session: Session,
    actor: Actor,
    embedder: Embedder,
    document_id: uuid.UUID,
    data: KnowledgeUpload,
) -> KnowledgeDocument:
    """Remplace le texte d'un document téléversé, réindexe et augmente sa version."""
    document = editable(session, document_id)
    body = clean_body(data.content)
    check_unique(session, data, document_id)
    fill(document, data, body, actor)
    document.version = str(int(document.version) + 1) if document.version.isdigit() else "2"
    index(session, embedder, document, admin_source(document))
    record_access(session, actor, "admin.knowledge_replaced", None, "kb_document", document.id)
    session.commit()
    return find(session, document.id)


def remove_document(session: Session, actor: Actor, document_id: uuid.UUID) -> None:
    """L'agent cesse aussitôt de le citer : ses fragments partent avec lui."""
    document = editable(session, document_id)
    record_access(session, actor, "admin.knowledge_removed", None, "kb_document", document.id)
    session.delete(document)
    session.commit()


def editable(session: Session, document_id: uuid.UUID) -> KbDocument:
    """Document téléversé depuis l'administration ; ceux de rag/sources se changent dans Git, pas
    ici.
    """
    document = session.get(KbDocument, document_id)
    if document is None:
        raise KnowledgeDocumentNotFoundError
    if document.origin != "admin":
        raise RepositoryDocumentError
    return document


def find(session: Session, document_id: uuid.UUID) -> KnowledgeDocument:
    """Document tel que la page l'affiche, après un ajout ou un remplacement."""
    return next(doc for doc in overview(session).documents if doc.id == document_id)
