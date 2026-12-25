"""Application FastAPI : middlewares, gestion des erreurs et routes sous /api/v1."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.body_limit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import RequestLogMiddleware, configure_logging
from app.core.security_headers import SecurityHeadersMiddleware
from app.routers import (
    admin,
    appointments,
    auth,
    catalogue,
    chat,
    desk,
    health,
    me,
    mfa,
    payments,
    therapist,
)


def create_app() -> FastAPI:
    """Construit l'application FastAPI : journaux, gestion des erreurs, middlewares, puis les
    routeurs sous /api/v1.

    Ordre des middlewares (le dernier ajouté s'exécute en premier) : journal de la requête,
    en-têtes de sécurité, CORS, limite de taille du corps. Uvicorn appelle cette fabrique avec
    « app.main:app ».
    """
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Clinique Physio Mont-Royal",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    # Le dernier middleware ajouté s'exécute en premier.
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLogMiddleware)

    register_error_handlers(app)

    # /health sert à l'hébergeur ; /api/v1/health est joignable par les clients.
    app.include_router(health.router, include_in_schema=False)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(mfa.router, prefix="/api/v1")
    app.include_router(catalogue.router, prefix="/api/v1")
    app.include_router(me.router, prefix="/api/v1")
    app.include_router(appointments.router, prefix="/api/v1")
    app.include_router(payments.router, prefix="/api/v1")
    app.include_router(therapist.router, prefix="/api/v1")
    app.include_router(desk.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")
    app.include_router(chat.router, prefix="/api/v1")
    return app


app = create_app()
