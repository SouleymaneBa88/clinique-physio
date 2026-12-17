from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Erreur prévue, renvoyée au client avec un code stable."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "bad_request"
    message = "Demande refusée"


class ConflictError(AppError):
    """Demande valide, mais impossible dans l'état actuel des données."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"
    message = "Demande en conflit avec l'état actuel"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        # Les applications traduisent le code ; le message aide au développement.
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": {"code": error.code, "message": error.message}},
        )

    @app.exception_handler(RequestValidationError)
    def handle_invalid_input(_: Request, error: RequestValidationError) -> JSONResponse:
        # La réponse standard recopie les valeurs reçues, dont les mots de passe.
        details = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": details}
        )
