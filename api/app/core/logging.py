"""Journaux applicatifs en JSON, une ligne par requête, avec son identifiant."""

import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("app.request")

REQUEST_FIELDS = ("method", "path", "status", "duration_ms")


class JsonFormatter(logging.Formatter):
    """Formate chaque ligne de journal en JSON, avec l'identifiant de la requête."""

    def format(self, record: logging.LogRecord) -> str:
        """Sérialise l'entrée : heure UTC, niveau, message, identifiant de requête et champs
        HTTP.
        """
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for field in REQUEST_FIELDS:
            if hasattr(record, field):
                entry[field] = getattr(record, field)
        if record.exc_info and record.exc_info[0]:
            # Le message d'une exception peut contenir des données personnelles :
            # seul son type est journalisé.
            entry["error_type"] = record.exc_info[0].__name__
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: str) -> None:
    """Installe le format JSON et coupe le journal d'accès d'uvicorn, qui contient des IP."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    # Le journal d'accès d'uvicorn contient l'adresse IP et les paramètres d'URL.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True


class RequestLogMiddleware:
    """Attribue un identifiant à chaque requête HTTP et journalise son résultat."""

    def __init__(self, app: ASGIApp) -> None:
        """Enveloppe l'application ASGI suivante."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Donne un identifiant à la requête, le renvoie dans X-Request-Id et journalise méthode,
        chemin, statut et durée.
        """
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            """Note le statut de la réponse et y ajoute l'en-tête X-Request-Id."""
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                ]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            # Le chemin est journalisé sans les paramètres d'URL.
            logger.info(
                "requête traitée",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            request_id_var.reset(token)
