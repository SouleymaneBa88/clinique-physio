"""Écrit le contrat de l'API dans docs/openapi.json.

    python -m scripts.export_openapi

Il réunit les routes écrites et les routes prévues, marquées « x-status: planned ».
"""

import json
import re
from pathlib import Path

from app.main import app
from scripts.planned_routes import PLANNED_ROUTES

PREFIX = "/api/v1"
TARGET = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def build_contract() -> dict:
    """Contrat OpenAPI de l'application, plus les routes prévues (scripts/planned_routes.py)
    marquées x-status: planned.
    """
    contract = json.loads(json.dumps(app.openapi()))
    for method, path, summary, access, release in PLANNED_ROUTES:
        operation = {
            "tags": ["Prévu"],
            "summary": summary,
            "description": f"Prévu pour {release}. Accès : {access}.",
            "x-status": "planned",
            "responses": {"501": {"description": "Pas encore disponible"}},
        }
        parameters = re.findall(r"\{(\w+)\}", path)
        if parameters:
            operation["parameters"] = [
                {"name": name, "in": "path", "required": True, "schema": {"type": "string"}}
                for name in parameters
            ]
        contract["paths"].setdefault(PREFIX + path, {}).setdefault(method, operation)
    return contract


def render() -> str:
    """Contrat en JSON indenté, tel qu'il est écrit dans docs/openapi.json."""
    return json.dumps(build_contract(), ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    TARGET.write_text(render(), encoding="utf-8")
    print(f"Contrat écrit dans {TARGET}")
