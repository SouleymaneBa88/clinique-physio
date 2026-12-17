import json
import re

from app.main import app
from scripts.export_openapi import PREFIX, TARGET, build_contract
from scripts.planned_routes import PLANNED_ROUTES


def shape(path: str) -> str:
    """Chemin sans le nom des paramètres."""
    return re.sub(r"\{\w+\}", "{}", path)


def outline(contract: dict) -> dict:
    return {
        "routes": {
            (method, path): (
                operation["summary"],
                operation.get("description"),
                sorted(p["name"] for p in operation.get("parameters", [])),
                sorted(operation["responses"]),
            )
            for path, operations in contract["paths"].items()
            for method, operation in operations.items()
        },
        "schemas": {
            name: sorted(schema.get("properties", {}))
            for name, schema in contract["components"]["schemas"].items()
        },
    }


def test_exported_contract_is_up_to_date():
    """En cas d'échec : python -m scripts.export_openapi"""
    exported = json.loads(TARGET.read_text(encoding="utf-8"))
    # Les détails dépendent de la version de FastAPI : on compare routes, textes et champs.
    assert outline(exported) == outline(build_contract())


def test_planned_routes_are_not_written_yet():
    written = {
        (method, shape(path))
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    planned = {(method, shape(PREFIX + path)) for method, path, *_ in PLANNED_ROUTES}
    assert planned & written == set()


def test_every_operation_is_documented():
    identifiers = []
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            assert operation.get("summary") and operation.get("tags"), (method, path)
            identifiers.append(operation["operationId"])
    assert len(identifiers) == len(set(identifiers))


def test_planned_routes_are_marked():
    operations = [o for path in build_contract()["paths"].values() for o in path.values()]
    planned = [o for o in operations if o.get("x-status") == "planned"]
    assert len(planned) == len(PLANNED_ROUTES)
