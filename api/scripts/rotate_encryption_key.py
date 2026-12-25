"""Rechiffre toutes les données sensibles avec la clé actuelle, après un changement de clé.

    python -m scripts.rotate_encryption_key            # rechiffre
    python -m scripts.rotate_encryption_key --check    # compte seulement

À lancer avec ENCRYPTION_KEY (nouvelle clé) et ENCRYPTION_KEY_PREVIOUS (ancienne clé).
Procédure complète : docs/exploitation.md.
"""

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.encryption import reencrypt
from app.models import AuditLog, ClinicalNote, Patient, Program, User
from app.services.clinical_notes import note_context
from app.services.mfa import secret_context
from app.services.patients import contact_context
from app.services.programs import notes_context

BATCH = 200


@dataclass(frozen=True)
class EncryptedField:
    """Colonne chiffrée à rechiffrer, avec la fonction qui donne son contexte de chiffrement."""

    model: type
    column: str
    context: Callable[[object], str]


# Tout nouveau champ chiffré doit être ajouté ici : un test le vérifie.
FIELDS = [
    EncryptedField(User, "mfa_secret_encrypted", secret_context),
    EncryptedField(Patient, "emergency_contact_encrypted", contact_context),
    EncryptedField(ClinicalNote, "content_encrypted", note_context),
    EncryptedField(Program, "notes_encrypted", notes_context),
]


@dataclass
class Report:
    """Bilan : valeurs rechiffrées, déjà à la nouvelle clé, et illisibles."""

    rewritten: int = 0
    current: int = 0
    unreadable: list[str] = field(default_factory=list)


def rotate(session: Session, write: bool = True) -> Report:
    """Relit chaque valeur chiffrée par lots et la réécrit avec la clé actuelle ; write=False
    compte seulement.
    """
    report = Report()
    for item in FIELDS:
        column = getattr(item.model, item.column)
        last_id = None
        while True:
            query = select(item.model).where(column.is_not(None)).order_by(item.model.id)
            if last_id is not None:
                query = query.where(item.model.id > last_id)
            # Seul ce script peut rechiffrer une note signée : le contenu reste le même.
            session.execute(select(func.set_config("clinique.key_rotation", "on", True)))
            # Verrou : une écriture de l'API pendant la rotation ne peut pas être écrasée.
            rows = session.scalars(query.limit(BATCH).with_for_update()).all()
            if not rows:
                break
            for row in rows:
                try:
                    value = reencrypt(getattr(row, item.column), item.context(row))
                except InvalidTag:
                    report.unreadable.append(f"{item.model.__tablename__}.{item.column}:{row.id}")
                    continue
                if value is None:
                    report.current += 1
                else:
                    report.rewritten += 1
                    if write:
                        setattr(row, item.column, value)
            last_id = rows[-1].id
            if write:
                session.commit()
            else:
                session.rollback()
    if write and report.rewritten:
        session.add(AuditLog(action="encryption.key_rotated", resource_type="encryption_key"))
        session.commit()
    return report


def main() -> None:
    """Point d'entrée : python -m scripts.rotate_encryption_key [--check]. Demande confirmation
    avant d'écrire.
    """
    parser = argparse.ArgumentParser(description="Rechiffre les données avec la clé actuelle.")
    parser.add_argument("--check", action="store_true", help="compter sans rien écrire")
    args = parser.parse_args()

    engine = get_engine()
    print(f"Base : {engine.url.host}/{engine.url.database}")
    if not args.check and input("Rechiffrer ? (oui/non) ").strip().lower() != "oui":
        sys.exit("Rien n'a été changé.")

    with Session(engine) as session:
        report = rotate(session, write=not args.check)
    verb = "à rechiffrer" if args.check else "rechiffrées"
    print(f"Valeurs {verb} : {report.rewritten} ; déjà à jour : {report.current}")
    if report.unreadable:
        # Identifiants seulement : jamais le contenu.
        print("Illisibles avec les deux clés :", ", ".join(report.unreadable))
        sys.exit(1)
    if args.check and report.rewritten:
        sys.exit(1)


if __name__ == "__main__":
    main()
