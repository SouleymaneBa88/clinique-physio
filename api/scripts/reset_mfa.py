"""Retire la MFA d'un compte dont le titulaire a perdu son téléphone.

    python -m scripts.reset_mfa therapeute1@example.com

À lancer après avoir vérifié l'identité de la personne. Elle devra la configurer de nouveau.
"""

import argparse
import sys
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import AuditLog, AuthSession, User
from app.services.mfa import remove_mfa


def reset_mfa(session: Session, email: str) -> bool:
    """Retire la MFA du compte et ferme ses sessions ; faux si le courriel est inconnu. À
    utiliser après avoir vérifié l'identité de la personne.
    """
    user = session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None:
        return False
    remove_mfa(user)
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    session.add(AuditLog(action="auth.mfa_reset", resource_type="user", resource_id=str(user.id)))
    session.commit()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Retire la MFA d'un compte.")
    parser.add_argument("email")
    with Session(get_engine()) as db:
        if not reset_mfa(db, parser.parse_args().email):
            sys.exit("Aucun compte avec cette adresse.")
    print("MFA retirée et sessions fermées.")
