"""Indexe rag/sources dans la base (L2-23). Usage, depuis api/ :

    .venv/bin/python -m scripts.ingest_knowledge [dossier]

Demande GEMINI_API_KEY dans api/.env. Relancer ne crée aucun doublon : seuls les
documents nouveaux ou modifiés sont revectorisés, et les documents retirés sont supprimés.
"""

import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.services.gemini import AssistantUnavailableError, get_gemini
from app.services.knowledge import SOURCES, InvalidSourceError, ingest


def main() -> int:
    """Indexe rag/sources (ou le dossier donné) dans pgvector et affiche le bilan ; 1 si un
    document est invalide.
    """
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCES
    try:
        gemini = get_gemini()
        with Session(get_engine()) as session:
            report = ingest(session, gemini, root)
    except InvalidSourceError as error:
        print(f"Document invalide : {error}")
        return 1
    except AssistantUnavailableError:
        print("Gemini est injoignable, ou GEMINI_API_KEY manque dans api/.env.")
        print("Le travail déjà fait est gardé : relancez la commande.")
        return 1
    print(
        f"{len(report.added)} ajoutés, {len(report.updated)} mis à jour, "
        f"{len(report.unchanged)} inchangés, {len(report.removed)} retirés ; "
        f"{report.chunks} fragments en tout."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
