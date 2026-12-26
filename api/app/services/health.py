"""Vérifie que la base de données répond."""

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def is_database_available(session: Session) -> bool:
    """Exécute « SELECT 1 » ; faux si la base ne répond pas."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("base de données injoignable")
        return False
    return True
