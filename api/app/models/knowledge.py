"""Base de connaissances de l'assistant (section 7.1, ADR 0010).

Ces tables ne sont reliées ni aux comptes ni aux patients : l'assistant ne lit
que des documents publics.
"""

import uuid
from datetime import date

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UuidPk

# gemini-embedding-001 réduit à 768 dimensions, puis normalisé (ADR 0010).
EMBEDDING_DIMENSIONS = 768


# Dépôt : rag/sources, géré dans Git et par l'ingestion. Administration : téléversé (B-ADM-06).
KB_ORIGINS = ("repository", "admin")


class KbDocument(Base):
    """Document de rag/sources, identifié par l'identifiant de son en-tête, ou téléversé
    par un administrateur ; seul ce dernier garde son texte pour être réindexé."""

    __tablename__ = "kb_documents"
    __table_args__ = (
        CheckConstraint("language IN ('fr', 'en')", name="language"),
        CheckConstraint("origin IN ('repository', 'admin')", name="origin"),
        CheckConstraint("origin = 'repository' OR body IS NOT NULL", name="admin_body"),
    )

    id: Mapped[UuidPk]
    source_id: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    published_on: Mapped[date]
    # Texte, modèle et dimension : changer de modèle réindexe le document.
    content_hash: Mapped[str] = mapped_column(Text)
    origin: Mapped[str] = mapped_column(Text, server_default=text("'repository'"))
    body: Mapped[str | None] = mapped_column(Text)
    filename: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[Timestamp]


class DocumentChunk(Base):
    """Fragment d'environ 300 à 800 jetons, avec son vecteur."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "position"),
        CheckConstraint("position >= 0", name="position"),
        Index(
            "ix_document_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[UuidPk]
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kb_documents.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    heading: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    tokens: Mapped[int]
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    created_at: Mapped[CreatedAt]
