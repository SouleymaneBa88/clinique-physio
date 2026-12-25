"""Ingestion de la base de connaissances dans pgvector (section 7.1, L2-23, ADR 0010).

Chaque document de rag/sources est découpé en fragments d'environ 300 à 800 jetons,
qui se chevauchent un peu, puis vectorisé. La réingestion compare une empreinte :
un document inchangé ne coûte aucun appel, et deux ingestions de suite ne créent
aucun doublon.

Appelé par : scripts/ingest_knowledge.py (documents de rag/sources), knowledge_admin.py (documents
téléversés) et assistant.py (recherche). Tables : kb_documents et document_chunks.
"""

import hashlib
import math
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.knowledge import EMBEDDING_DIMENSIONS, DocumentChunk, KbDocument
from app.services.gemini import Embedder

SOURCES = Path(__file__).resolve().parents[3] / "rag" / "sources"
REQUIRED = ("id", "title", "language", "category", "version", "date")
LANGUAGES = ("fr", "en")

# Estimation sans appel au fournisseur : environ 1,3 jeton par mot en français et en anglais.
TOKENS_PER_WORD = 1.3
MIN_TOKENS = 300
MAX_TOKENS = 800
OVERLAP_TOKENS = 60
# Change si le découpage change : tous les documents sont alors réindexés.
CHUNKER_VERSION = "1"


class InvalidSourceError(ValueError):
    """Document mal formé : l'ingestion s'arrête avant tout appel."""


@dataclass(frozen=True)
class Source:
    """Document de rag/sources : métadonnées de l'en-tête YAML, corps et texte brut."""

    path: Path
    meta: dict[str, str]
    body: str
    raw: str

    @property
    def title(self) -> str:
        """Titre du document, cité par l'assistant."""
        return self.meta["title"]


@dataclass(frozen=True)
class Block:
    """Paragraphe, liste ou tableau, avec le titre de sa section."""

    heading: str
    text: str


@dataclass(frozen=True)
class Chunk:
    """Fragment prêt à vectoriser : position, titres de section, texte et nombre de jetons
    estimé.
    """

    position: int
    headings: tuple[str, ...]
    content: str
    tokens: int

    @property
    def heading(self) -> str:
        """Titres de section du fragment, séparés par « / »."""
        return " / ".join(self.headings)


@dataclass
class IngestReport:
    """Bilan d'une ingestion : documents ajoutés, modifiés, inchangés et retirés, et nombre de
    fragments.
    """

    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    chunks: int = 0


def estimate_tokens(text: str) -> int:
    """Estimation du nombre de jetons, à 1,3 par mot, sans appeler le fournisseur."""
    return math.ceil(len(text.split()) * TOKENS_PER_WORD)


def read_source(path: Path) -> Source:
    """Lit un fichier .md de rag/sources et son en-tête de métadonnées entre « --- »."""
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.DOTALL)
    if not match:
        raise InvalidSourceError(f"{path.name} : en-tête de métadonnées absent")
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    missing = [key for key in REQUIRED if not meta.get(key)]
    if missing:
        raise InvalidSourceError(f"{path.name} : métadonnées manquantes {missing}")
    if meta["language"] not in LANGUAGES:
        raise InvalidSourceError(f"{path.name} : langue {meta['language']!r}")
    try:
        date.fromisoformat(meta["date"])
    except ValueError as error:
        raise InvalidSourceError(f"{path.name} : date {meta['date']!r}") from error
    return Source(path, meta, match.group(2), raw)


def load_sources(root: Path = SOURCES) -> list[Source]:
    """Tous les documents de rag/sources ; refuse deux documents de même identifiant."""
    sources = [read_source(path) for path in sorted(root.glob("*/*.md"))]
    seen = set()
    for source in sources:
        if source.meta["id"] in seen:
            raise InvalidSourceError(f"identifiant {source.meta['id']!r} en double")
        seen.add(source.meta["id"])
    return sources


def blocks(source: Source) -> list[Block]:
    """Paragraphes, listes et tableaux, chacun avec le titre de sa section."""
    heading = source.title
    found = []
    for part in re.split(r"\n\s*\n", source.body.strip()):
        part = part.strip()
        if not part:
            continue
        title = re.match(r"(#{1,6})\s+(.*)", part)
        if title and "\n" not in part:
            # Le titre du document (#) est déjà le titre de chaque fragment.
            if len(title.group(1)) > 1:
                heading = title.group(2).strip()
            continue
        found += [Block(heading, piece) for piece in split_long(part)]
    return found


def split_long(text: str) -> list[str]:
    """Coupe entre phrases un bloc plus long qu'un fragment."""
    if estimate_tokens(text) <= MAX_TOKENS:
        return [text]
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        candidate = f"{current} {sentence}".strip()
        if current and estimate_tokens(candidate) > MAX_TOKENS // 2:
            pieces.append(current)
            candidate = sentence
        current = candidate
    return [*pieces, current] if current else pieces


def tail(text: str, tokens: int) -> str:
    """Dernières phrases d'un bloc, jusqu'à environ `tokens` jetons : le chevauchement."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    kept: list[str] = []
    while sentences and estimate_tokens(" ".join(kept)) < tokens:
        kept.insert(0, sentences.pop())
    return " ".join(kept)


def chunk_source(source: Source) -> list[Chunk]:
    """Regroupe les blocs en fragments de taille semblable, entre 300 et 800 jetons environ.

    Le nombre de fragments vient de la longueur du document ; chaque coupure se fait
    entre deux blocs, et le fragment suivant reprend la fin du précédent.
    """
    found = blocks(source)
    total = sum(estimate_tokens(block.text) for block in found)
    count = max(1, total // MIN_TOKENS, math.ceil(total / MAX_TOKENS))
    share = total / count
    groups: list[list[Block]] = []
    current: list[Block] = []
    size = 0
    for block in found:
        tokens = estimate_tokens(block.text)
        full = size + tokens > MAX_TOKENS or (size >= share and len(groups) < count - 1)
        if current and full:
            groups.append(current)
            last = current[-1]
            overlap = Block(last.heading, tail(last.text, OVERLAP_TOKENS))
            current, size = [overlap], estimate_tokens(overlap.text)
        current.append(block)
        size += tokens
    if current:
        groups.append(current)
    return [render(position, group) for position, group in enumerate(groups)]


def render(position: int, group: list[Block]) -> Chunk:
    """Assemble des blocs en un fragment, en répétant le titre de section quand il change."""
    lines, headings = [], []
    for block in group:
        if not headings or headings[-1] != block.heading:
            headings.append(block.heading)
            lines.append(f"## {block.heading}")
        lines.append(block.text)
    content = "\n\n".join(lines)
    return Chunk(position, tuple(headings), content, estimate_tokens(content))


def embedding_text(source: Source, chunk: Chunk) -> str:
    """Le titre du document aide à retrouver un fragment court."""
    return f"{source.title}\n\n{chunk.content}"


def content_hash(source: Source, model: str) -> str:
    """Empreinte du document, du modèle d'embeddings, de la dimension et de la version du
    découpage : si l'un change, le document est réindexé.
    """
    signature = f"{model}\n{EMBEDDING_DIMENSIONS}\n{CHUNKER_VERSION}\n{source.raw}"
    return hashlib.sha256(signature.encode()).hexdigest()


def index(session: Session, embedder: Embedder, document: KbDocument, source: Source) -> None:
    """Découpe et vectorise le document, puis remplace ses fragments. Les vecteurs sont
    demandés avant toute écriture : une panne du fournisseur ne laisse rien à moitié fait."""
    chunks = chunk_source(source)
    vectors = embedder.embed(
        [embedding_text(source, chunk) for chunk in chunks], "RETRIEVAL_DOCUMENT"
    )
    if document.id is not None:
        session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    document.content_hash = content_hash(source, embedder.model)
    document.updated_at = datetime.now(UTC)
    if document.id is None:
        session.add(document)
    session.flush()
    session.add_all(
        DocumentChunk(
            document_id=document.id,
            position=chunk.position,
            heading=chunk.heading,
            content=chunk.content,
            tokens=chunk.tokens,
            embedding=vector,
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    )


def admin_source(document: KbDocument) -> Source:
    """Un document téléversé, vu comme une source : son texte est gardé en base."""
    meta = {
        "id": document.source_id,
        "title": document.title,
        "language": document.language,
        "category": document.category,
        "version": document.version,
        "date": document.published_on.isoformat(),
    }
    header = "\n".join(f"{key}: {value}" for key, value in meta.items())
    body = document.body or ""
    return Source(Path(document.filename or "document.md"), meta, body, f"{header}\n{body}")


def ingest(session: Session, embedder: Embedder, root: Path = SOURCES) -> IngestReport:
    """Synchronise la base avec rag/sources. Chaque document est enregistré à part :
    une panne du fournisseur garde le travail fait, et la reprise saute ces documents.

    Les documents téléversés par l'administration restent ; ils ne sont réindexés que si
    le modèle ou le découpage change."""
    sources = load_sources(root)
    report = IngestReport()
    documents = list(session.scalars(select(KbDocument)))
    existing = {doc.source_id: doc for doc in documents if doc.origin == "repository"}

    for source in sources:
        source_id = source.meta["id"]
        document = existing.get(source_id)
        if document is not None and document.content_hash == content_hash(source, embedder.model):
            report.unchanged.append(source_id)
            continue
        if document is None:
            document = KbDocument(source_id=source_id, origin="repository")
            report.added.append(source_id)
        else:
            report.updated.append(source_id)
        document.title = source.title
        document.language = source.meta["language"]
        document.category = source.meta["category"]
        document.version = source.meta["version"]
        document.published_on = date.fromisoformat(source.meta["date"])
        index(session, embedder, document, source)
        session.commit()

    for document in documents:
        if document.origin != "admin":
            continue
        source = admin_source(document)
        if document.content_hash == content_hash(source, embedder.model):
            report.unchanged.append(document.source_id)
            continue
        index(session, embedder, document, source)
        session.commit()
        report.updated.append(document.source_id)

    kept = {source.meta["id"] for source in sources}
    for source_id, document in existing.items():
        if source_id not in kept:
            session.delete(document)
            report.removed.append(source_id)
    session.commit()
    report.chunks = len(session.scalars(select(DocumentChunk.id)).all())
    return report
