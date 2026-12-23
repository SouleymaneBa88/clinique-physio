"""Limite la taille des requêtes : 64 Ko, et 512 Ko pour les documents de l'assistant."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Largement assez pour du JSON.
MAX_BODY_BYTES = 64 * 1024
# Le texte d'un document de l'assistant (B-ADM-06) : 100 000 caractères, accents et
# échappements JSON compris.
DOCUMENT_PATH = "/api/v1/admin/knowledge"
MAX_DOCUMENT_BYTES = 512 * 1024


def body_limit(path: str) -> int:
    return MAX_DOCUMENT_BYTES if path.startswith(DOCUMENT_PATH) else MAX_BODY_BYTES


class BodyLimitMiddleware:
    """Refuse un corps trop gros avant de le garder entier en mémoire."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # L'en-tête Content-Length peut manquer ou mentir : on compte les octets reçus.
        messages: list[Message] = []
        limit = body_limit(scope.get("path", ""))
        size = 0
        more = True
        while more:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            more = message.get("more_body", False)
            if size > limit:
                error = {"code": "body_too_large", "message": "Requête trop volumineuse"}
                await JSONResponse({"detail": error}, status_code=413)(scope, receive, send)
                return

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)
