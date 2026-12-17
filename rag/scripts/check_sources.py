"""Vérifie la base de connaissances de l'assistant (section 7.1, étape 1).

Usage : python rag/scripts/check_sources.py [dossier]

Chaque document Markdown porte un en-tête de métadonnées (titre, langue, version,
date...). La base compte au moins 25 documents et 15 000 mots, en français et en
anglais, et ne contient aucun renseignement personnel.
"""

import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[1] / "sources"
REQUIRED = ("id", "title", "language", "category", "version", "date", "translation")
LANGUAGES = ("fr", "en")
MIN_DOCUMENTS = 25
MIN_WORDS = 15_000

# Seules les coordonnées de démonstration sont permises.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
HEALTH_CARD = re.compile(r"\b[A-Z]{4} ?\d{4} ?\d{4}\b")


@dataclass(frozen=True)
class Document:
    path: Path
    meta: dict[str, str]
    body: str

    @property
    def words(self) -> int:
        return len(re.findall(r"\w+(?:['’-]\w+)*", self.body))


def read(path: Path) -> Document:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not match:
        return Document(path, {}, text)
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    return Document(path, meta, match.group(2))


def load(root: Path = SOURCES) -> list[Document]:
    return [read(path) for path in sorted(root.glob("*/*.md"))]


def problems(documents: list[Document]) -> list[str]:
    found = []
    ids = {}
    for doc in documents:
        name = f"{doc.path.parent.name}/{doc.path.name}"
        missing = [key for key in REQUIRED if not doc.meta.get(key)]
        if missing:
            found.append(f"{name} : métadonnées manquantes {missing}")
            continue
        if doc.meta["language"] != doc.path.parent.name or doc.meta["language"] not in LANGUAGES:
            found.append(f"{name} : langue {doc.meta['language']!r} hors de son dossier")
        try:
            date.fromisoformat(doc.meta["date"])
        except ValueError:
            found.append(f"{name} : date {doc.meta['date']!r} invalide (AAAA-MM-JJ)")
        if doc.meta["id"] in ids:
            found.append(f"{name} : identifiant {doc.meta['id']!r} en double")
        ids[doc.meta["id"]] = doc
        found += [f"{name} : {issue}" for issue in personal_data(doc.body)]

    for id_, doc in ids.items():
        other = ids.get(doc.meta["translation"])
        if other is None or other.meta["translation"] != id_:
            found.append(
                f"{id_} : traduction {doc.meta['translation']!r} absente ou non réciproque"
            )
        elif other.meta["language"] == doc.meta["language"]:
            found.append(f"{id_} : sa traduction est dans la même langue")

    if len(documents) < MIN_DOCUMENTS:
        found.append(f"{len(documents)} documents, il en faut au moins {MIN_DOCUMENTS}")
    words = sum(doc.words for doc in documents)
    if words < MIN_WORDS:
        found.append(f"{words} mots, il en faut au moins {MIN_WORDS}")
    return found


def personal_data(text: str) -> list[str]:
    issues = []
    for email in EMAIL.finditer(text):
        if not email.group().endswith("@example.com"):
            issues.append(f"courriel {email.group()!r}")
    for phone in PHONE.finditer(text):
        if re.sub(r"\D", "", phone.group())[3:6] != "555":
            issues.append(f"téléphone {phone.group()!r}")
    issues += [f"numéro d'assurance maladie {m.group()!r}" for m in HEALTH_CARD.finditer(text)]
    return issues


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCES
    documents = load(root)
    found = problems(documents)
    for problem in found:
        print(problem)
    by_language = {
        lang: sum(d.meta.get("language") == lang for d in documents) for lang in LANGUAGES
    }
    words = sum(doc.words for doc in documents)
    print(f"{len(documents)} documents {by_language}, {words} mots")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
