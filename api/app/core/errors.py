from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class ConflictError(Exception):
    """Demande valide, mais impossible dans l'état actuel des données."""

    code = "conflict"
    message = "Demande en conflit avec l'état actuel"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ConflictError)
    def handle_conflict(_: Request, error: ConflictError) -> JSONResponse:
        # Les applications traduisent le code ; le message aide au développement.
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": {"code": error.code, "message": error.message}},
        )
