"""Connexion à PostgreSQL, sessions SQLAlchemy et conventions de nommage des contraintes."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Classe mère de tous les modèles."""

    # Des noms de contraintes prévisibles permettent de les modifier dans une migration.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


@lru_cache
def get_engine() -> Engine:
    """Moteur SQLAlchemy vers DATABASE_URL (compte clinique_api, aux droits réduits)."""
    # pool_pre_ping rouvre les connexions coupées quand Neon se met en veille.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )


def get_session() -> Iterator[Session]:
    """Dépendance FastAPI : une session SQLAlchemy par requête, fermée à la fin."""
    with Session(get_engine()) as session:
        yield session
