import json
import logging

from app.core.logging import JsonFormatter


def test_security_headers_are_present(client):
    headers = client.get("/health").headers

    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"
    assert "strict-transport-security" in headers


def test_cors_accepts_only_known_origins(client):
    known = client.get("/health", headers={"Origin": "http://localhost:5175"})
    unknown = client.get("/health", headers={"Origin": "https://malveillant.example"})

    assert known.headers["access-control-allow-origin"] == "http://localhost:5175"
    assert "access-control-allow-origin" not in unknown.headers


def test_each_request_has_its_own_id(client):
    first = client.get("/health").headers["x-request-id"]
    second = client.get("/health").headers["x-request-id"]

    assert first != second


def test_query_string_is_not_logged(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.request"):
        client.get("/health?courriel=patient@example.com")

    record = next(r for r in caplog.records if r.name == "app.request")
    line = JsonFormatter().format(record)
    assert json.loads(line)["path"] == "/health"
    assert "patient@example.com" not in line


def test_exception_message_is_not_logged():
    try:
        raise ValueError("patient@example.com")
    except ValueError as error:
        record = logging.LogRecord(
            "app", logging.ERROR, "", 0, "échec", None, (ValueError, error, error.__traceback__)
        )

    entry = json.loads(JsonFormatter().format(record))
    assert entry["error_type"] == "ValueError"
    assert "patient@example.com" not in json.dumps(entry)
