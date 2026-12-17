from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Largement assez pour du JSON. L'envoi de documents aura sa propre limite.
MAX_BODY_BYTES = 64 * 1024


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
        size = 0
        more = True
        while more:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            more = message.get("more_body", False)
            if size > MAX_BODY_BYTES:
                error = {"code": "body_too_large", "message": "Requête trop volumineuse"}
                await JSONResponse({"detail": error}, status_code=413)(scope, receive, send)
                return

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)
