from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Classe mère de tous les modèles."""


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping rouvre les connexions coupées quand Neon se met en veille.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
