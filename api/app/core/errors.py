"""Erreurs prévues de l'API : chacune porte un statut HTTP et un code stable que
les clients traduisent, renvoyés sous la forme {"detail": {"code", "message"}}."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.background import BackgroundTask


class AppError(Exception):
    """Erreur prévue, renvoyée au client avec un code stable."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "bad_request"
    message = "Demande refusée"
    headers: dict[str, str] | None = None
    # FastAPI abandonne les tâches de fond d'une route qui échoue : l'erreur porte la sienne.
    background: BackgroundTask | None = None


class UnauthorizedError(AppError):
    """L'appelant doit se connecter de nouveau."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "not_authenticated"
    message = "Connexion requise"
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    """403 : le rôle de l'utilisateur ne permet pas cette action."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"
    message = "Accès refusé"


class NotFoundError(AppError):
    """404 : ressource inconnue, ou qu'on ne dit pas exister."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"
    message = "Élément introuvable"


class ConflictError(AppError):
    """Demande valide, mais impossible dans l'état actuel des données."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"
    message = "Demande en conflit avec l'état actuel"


def register_error_handlers(app: FastAPI) -> None:
    """Branche les réponses d'erreur communes, de la forme {"detail": {"code": ..., "message":
    ...}} pour une AppError.
    """

    @app.exception_handler(AppError)
    def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        """Transforme une AppError en réponse JSON avec son statut et son code stable."""
        # Les applications traduisent le code ; le message aide au développement.
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": {"code": error.code, "message": error.message}},
            headers=error.headers,
            background=error.background,
        )

    @app.exception_handler(RequestValidationError)
    def handle_invalid_input(_: Request, error: RequestValidationError) -> JSONResponse:
        """422 pour une saisie invalide, sans recopier les valeurs reçues."""
        # La réponse standard recopie les valeurs reçues, dont les mots de passe.
        details = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": details}
        )
