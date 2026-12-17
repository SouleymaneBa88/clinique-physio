"""Base de connaissances de l'assistant : au moins 25 documents FR et EN, 15 000 mots,
métadonnées complètes et aucun renseignement personnel (section 7.1, L2-22)."""

import importlib.util
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parents[2] / "rag" / "scripts" / "check_sources.py"
spec = importlib.util.spec_from_file_location("check_sources", CHECKER)
check_sources = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_sources)


def test_knowledge_base_meets_the_requirements():
    documents = check_sources.load()

    assert check_sources.problems(documents) == []
    assert len(documents) >= 25
    assert sum(doc.words for doc in documents) >= 15_000
    assert {doc.meta["language"] for doc in documents} == {"fr", "en"}


def test_every_document_has_its_translation():
    documents = check_sources.load()
    languages = [doc.meta["language"] for doc in documents]

    assert languages.count("fr") == languages.count("en")


def write(root, folder, name, **meta):
    values = {
        "id": f"{name}-{folder}",
        "title": "Titre",
        "language": folder,
        "category": "politiques",
        "version": "1.0",
        "date": "2026-12-17",
        "translation": f"{name}-{'en' if folder == 'fr' else 'fr'}",
    } | meta
    header = "\n".join(f"{key}: {value}" for key, value in values.items() if value is not None)
    body = meta.get("body", "Texte de démonstration.")
    path = root / folder / f"{name}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"---\n{header}\n---\n\n{body}\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"title": None}, "métadonnées manquantes ['title']"),
        ({"language": "en"}, "hors de son dossier"),
        ({"date": "17/12/2026"}, "date '17/12/2026' invalide"),
        ({"translation": "inconnu-en"}, "absente ou non réciproque"),
        ({"body": "Écrivez à anne.tremblay@gmail.com"}, "courriel"),
        ({"body": "Appelez au 514-872-1234"}, "téléphone"),
        ({"body": "Carte TREA 9001 0112"}, "numéro d'assurance maladie"),
    ],
)
def test_checker_finds_problems(tmp_path, change, expected):
    write(tmp_path, "fr", "doc", **change)
    write(tmp_path, "en", "doc")

    found = check_sources.problems(check_sources.load(tmp_path))

    assert any(expected in problem for problem in found), found


def test_demonstration_contacts_are_allowed():
    assert check_sources.personal_data("514-555-0123, confidentialite@example.com") == []


def test_small_base_is_refused(tmp_path):
    write(tmp_path, "fr", "doc")
    write(tmp_path, "en", "doc")

    found = check_sources.problems(check_sources.load(tmp_path))

    assert "2 documents, il en faut au moins 25" in found
    assert any("mots, il en faut au moins 15000" in problem for problem in found)
