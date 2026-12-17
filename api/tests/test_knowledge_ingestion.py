"""Ingestion de la base de connaissances dans pgvector (section 7.1, L2-23)."""

import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select

import app.services.gemini as gemini_module
import app.services.knowledge as knowledge_module
from app.models import DocumentChunk, KbDocument
from app.services.gemini import AssistantUnavailableError
from app.services.knowledge import (
    MAX_TOKENS,
    MIN_TOKENS,
    SOURCES,
    InvalidSourceError,
    chunk_source,
    estimate_tokens,
    ingest,
    load_sources,
)
from tests.fake_gemini import FakeEmbedder, vector


@pytest.fixture
def sources(tmp_path) -> Path:
    """Copie de quatre documents réels (deux paires FR/EN), modifiable sans risque."""
    for name in (
        "fr/politique-annulation.md",
        "en/cancellation-policy.md",
        "fr/quoi-apporter.md",
        "en/what-to-bring.md",
    ):
        target = tmp_path / name
        target.parent.mkdir(exist_ok=True)
        shutil.copy(SOURCES / name, target)
    return tmp_path


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


# Découpage


def test_real_sources_are_cut_into_chunks_of_300_to_800_tokens():
    for source in load_sources():
        chunks = chunk_source(source)
        assert [chunk.position for chunk in chunks] == list(range(len(chunks)))
        for chunk in chunks:
            assert MIN_TOKENS <= chunk.tokens <= MAX_TOKENS, (source.meta["id"], chunk.tokens)


def test_long_document_is_cut_with_overlap():
    [source] = [s for s in load_sources() if s.meta["id"] == "booking-policy-en"]

    first, second = chunk_source(source)

    last_paragraph = first.content.split("\n\n")[-1]
    shared = second.content.split("\n\n")[1]
    assert last_paragraph.endswith(shared)
    assert 0 < estimate_tokens(shared) < 150
    assert first.headings[0] == "Booking Policy"
    assert "Need help?" in second.headings


def test_every_chunk_keeps_its_section_titles():
    [source] = [s for s in load_sources() if s.meta["id"] == "politique-annulation-fr"]

    chunks = chunk_source(source)

    assert all(chunk.content.startswith("## ") for chunk in chunks)
    assert "La règle des 24 heures" in " / ".join(chunk.heading for chunk in chunks)


def test_very_long_paragraph_is_split_between_sentences(tmp_path):
    sentence = "Le dépôt est remboursé lorsque vous annulez au moins un jour avant. "
    folder = tmp_path / "fr"
    folder.mkdir()
    (folder / "long.md").write_text(
        "---\nid: long-fr\ntitle: Long\nlanguage: fr\ncategory: faq\nversion: 1\n"
        f"date: 2026-12-17\n---\n\n# Long\n\n{sentence * 120}\n",
        encoding="utf-8",
    )

    [source] = load_sources(tmp_path)
    chunks = chunk_source(source)

    assert len(chunks) > 1
    assert all(chunk.tokens <= MAX_TOKENS for chunk in chunks)


# Ingestion


def test_first_ingestion_stores_every_document_and_chunk(session):
    embedder = FakeEmbedder()

    report = ingest(session, embedder)

    sources = load_sources()
    assert len(report.added) == len(sources) == count(session, KbDocument)
    assert report.chunks == count(session, DocumentChunk) == embedder.texts
    assert {task for _, task in embedder.calls} == {"RETRIEVAL_DOCUMENT"}
    document = session.scalar(
        select(KbDocument).where(KbDocument.source_id == "politique-annulation-fr")
    )
    assert (document.title, document.language, document.category, document.version) == (
        "Politique d'annulation et de report",
        "fr",
        "politiques",
        "1.0",
    )


def test_second_ingestion_creates_no_duplicate_and_calls_nothing(session):
    ingest(session, FakeEmbedder())
    chunks = count(session, DocumentChunk)
    embedder = FakeEmbedder()

    report = ingest(session, embedder)

    assert (report.added, report.updated, report.removed) == ([], [], [])
    assert len(report.unchanged) == count(session, KbDocument)
    assert count(session, DocumentChunk) == chunks
    assert embedder.calls == []


def test_changed_document_is_reindexed_alone(session, sources):
    ingest(session, FakeEmbedder(), sources)
    path = sources / "fr" / "quoi-apporter.md"
    path.write_text(path.read_text() + "\nApportez aussi une bouteille d'eau.\n")
    embedder = FakeEmbedder()

    report = ingest(session, embedder, sources)

    assert report.updated == ["quoi-apporter-fr"]
    assert len(report.unchanged) == 3
    assert all("bouteille d'eau" in text for text in embedder.calls[0][0][-1:])
    contents = session.scalars(select(DocumentChunk.content)).all()
    assert sum("bouteille d'eau" in content for content in contents) == 1


def test_removed_document_is_deleted_with_its_chunks(session, sources):
    ingest(session, FakeEmbedder(), sources)
    (sources / "en" / "what-to-bring.md").unlink()

    report = ingest(session, FakeEmbedder(), sources)

    assert report.removed == ["what-to-bring-en"]
    assert count(session, KbDocument) == 3
    titles = session.scalars(
        select(KbDocument.title).join(DocumentChunk, DocumentChunk.document_id == KbDocument.id)
    ).all()
    assert "What to Bring to Your Appointment" not in titles


def test_new_embedding_model_reindexes_everything(session, sources):
    ingest(session, FakeEmbedder("modele-a"), sources)

    report = ingest(session, FakeEmbedder("modele-b"), sources)

    assert len(report.updated) == 4
    assert report.unchanged == []


def test_invalid_document_stops_before_any_call(session, sources):
    (sources / "fr" / "casse.md").write_text("Pas d'en-tête.\n", encoding="utf-8")
    embedder = FakeEmbedder()

    with pytest.raises(InvalidSourceError, match="casse.md"):
        ingest(session, embedder, sources)

    assert embedder.calls == []
    assert count(session, KbDocument) == 0


@pytest.mark.parametrize(
    ("header", "message"),
    [
        ("id: x-fr\ntitle: X\nlanguage: de\ncategory: c\nversion: 1\ndate: 2026-12-17", "langue"),
        ("id: x-fr\ntitle: X\nlanguage: fr\ncategory: c\nversion: 1\ndate: hier", "date"),
        ("id: x-fr\nlanguage: fr\ncategory: c\nversion: 1\ndate: 2026-12-17", "manquantes"),
    ],
)
def test_bad_metadata_is_refused(tmp_path, header, message):
    folder = tmp_path / "fr"
    folder.mkdir()
    (folder / "x.md").write_text(f"---\n{header}\n---\n\n# X\n\nTexte.\n", encoding="utf-8")

    with pytest.raises(InvalidSourceError, match=message):
        load_sources(tmp_path)


def test_duplicate_identifier_is_refused(sources):
    shutil.copy(sources / "fr" / "quoi-apporter.md", sources / "fr" / "copie.md")

    with pytest.raises(InvalidSourceError, match="en double"):
        load_sources(sources)


def test_provider_failure_keeps_finished_documents(session, sources):
    with pytest.raises(AssistantUnavailableError):
        ingest(session, FakeEmbedder(fail_after=2), sources)
    assert count(session, KbDocument) == 2

    embedder = FakeEmbedder()
    report = ingest(session, embedder, sources)

    assert len(report.added) == 2
    assert len(report.unchanged) == 2
    assert count(session, KbDocument) == 4


def test_nearest_chunk_is_found_by_cosine_distance(session):
    ingest(session, FakeEmbedder())
    question = vector("annulation moins de 24 heures dépôt conservé frais annulation tardive")

    titles = session.scalars(
        select(KbDocument.title)
        .join(DocumentChunk, DocumentChunk.document_id == KbDocument.id)
        .where(KbDocument.language == "fr")
        .order_by(DocumentChunk.embedding.cosine_distance(question))
        .limit(3)
    ).all()

    assert "Politique d'annulation et de report" in titles


def test_knowledge_code_never_touches_patient_data():
    """L'assistant ne lit que des documents publics (ADR 0010)."""
    forbidden = {"Patient", "Appointment", "ClinicalNote", "Program", "User", "AuditLog"}
    for module in (knowledge_module, gemini_module):
        assert forbidden.isdisjoint(vars(module)), module.__name__


def test_script_explains_a_missing_key(monkeypatch, capsys):
    from scripts import ingest_knowledge

    def no_key():
        raise AssistantUnavailableError

    monkeypatch.setattr(ingest_knowledge, "get_gemini", no_key)
    monkeypatch.setattr("sys.argv", ["ingest_knowledge"])

    assert ingest_knowledge.main() == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().out


def test_script_reports_an_invalid_document(monkeypatch, capsys, tmp_path):
    from scripts import ingest_knowledge

    (tmp_path / "fr").mkdir()
    (tmp_path / "fr" / "x.md").write_text("Sans en-tête\n", encoding="utf-8")
    monkeypatch.setattr(ingest_knowledge, "get_gemini", FakeEmbedder)
    monkeypatch.setattr("sys.argv", ["ingest_knowledge", str(tmp_path)])

    assert ingest_knowledge.main() == 1
    assert "Document invalide" in capsys.readouterr().out
