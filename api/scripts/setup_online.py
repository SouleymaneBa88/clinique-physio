"""Prépare la base en ligne : compte restreint de l'API, puis données de démonstration.

    python -m scripts.setup_online

Le script demande l'URL du propriétaire sans l'afficher. Il écrit les deux URL à copier dans
Render dans api/.env.render, un fichier ignoré par Git, à effacer ensuite.
"""

import os
import secrets
import sys
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy import URL, create_engine, make_url
from sqlalchemy.orm import Session

from app.core.clinic_time import clinic_today
from scripts.seed import MIN_PASSWORD_LENGTH, seed

API_ACCOUNT = "clinique_app"
API_ROLE = "clinique_api"
OUTPUT = Path(__file__).resolve().parent.parent / ".env.render"


class SetupError(Exception):
    """Arrêt prévu du script, avec un message pour la personne qui l'exécute."""

    pass


def connect(url: URL) -> psycopg.Connection:
    """Connexion psycopg directe avec l'URL du propriétaire de la base."""
    return psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False), connect_timeout=15
    )


def account_exists(owner: URL, account: str = API_ACCOUNT) -> bool:
    """Vrai si le compte PostgreSQL de l'API existe déjà."""
    with connect(owner) as db:
        query = "SELECT 1 FROM pg_roles WHERE rolname = %s"
        return db.execute(query, [account]).fetchone() is not None


def create_account(owner: URL, account: str = API_ACCOUNT) -> URL:
    """Crée le compte de l'API, ou change son mot de passe, et renvoie son URL."""
    password = secrets.token_hex(24)
    action = "ALTER" if account_exists(owner, account) else "CREATE"
    with connect(owner) as db:
        db.execute(
            sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(
                sql.SQL(action), sql.Identifier(account), sql.Literal(password)
            )
        )
        db.execute(
            sql.SQL("GRANT {} TO {}").format(sql.Identifier(API_ROLE), sql.Identifier(account))
        )
    return owner.set(username=account, password=password)


def check_account(api: URL) -> None:
    """Le compte lit la base, mais ne touche ni au schéma ni au journal d'audit."""
    with connect(api) as db:
        db.execute("SELECT 1 FROM users LIMIT 1")
    for forbidden in (
        "DELETE FROM audit_logs",
        "UPDATE audit_logs SET action = action",
        "CREATE TABLE essai_interdit (id int)",
        "ALTER TABLE audit_logs DISABLE TRIGGER ALL",
    ):
        with connect(api) as db:
            try:
                db.execute(forbidden)
            except psycopg.errors.InsufficientPrivilege:
                db.rollback()
                continue
            db.rollback()
        raise SetupError(f"Le compte a trop de droits : {forbidden}")


def write_urls(api: URL, owner: URL, path: Path = OUTPUT) -> None:
    """Écrit DATABASE_URL et MIGRATION_DATABASE_URL dans api/.env.render, lisible par le seul
    utilisateur.
    """
    path.unlink(missing_ok=True)
    # Lisible par le seul utilisateur de la machine, dès la création.
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        for name, url in (("DATABASE_URL", api), ("MIGRATION_DATABASE_URL", owner)):
            file.write(f"{name}={url.render_as_string(hide_password=False)}\n")


def read_owner_url() -> URL:
    """Demande l'URL du propriétaire sans l'afficher et vérifie qu'elle est complète."""
    text = getpass("URL du propriétaire, copiée de Neon (rien ne s'affiche) : ").strip()
    try:
        url = make_url(text)
    except Exception:
        # Sans le détail : le message d'origine peut contenir l'URL.
        raise SetupError("Cette URL n'est pas valide.") from None
    if not url.drivername.startswith("postgresql") or not (url.password and url.database):
        raise SetupError("Il faut l'URL complète : postgresql://compte:motdepasse@serveur/base")
    if url.username == API_ACCOUNT:
        raise SetupError("Il faut le compte propriétaire, pas celui de l'API.")
    return url.set(drivername="postgresql+psycopg")


def read_demo_password() -> str | None:
    """Demande deux fois le mot de passe des comptes de démonstration ; None pour sauter cette
    étape.
    """
    while True:
        password = getpass("Mot de passe des comptes de démonstration (vide pour sauter) : ")
        if not password:
            return None
        if len(password) < MIN_PASSWORD_LENGTH:
            print("Trop court : choisir une phrase plus longue.")
        elif getpass("Le même mot de passe : ") == password:
            return password
        else:
            print("Les deux saisies sont différentes.")


def main() -> None:
    """Crée le compte restreint de l'API, écrit les URL pour Render, puis ajoute les données de
    démonstration si demandé.
    """
    owner = read_owner_url()
    print(f"Serveur : {owner.host}, base : {owner.database}")
    if account_exists(owner):
        print(f"{API_ACCOUNT} existe déjà. Son mot de passe va changer : mettre Render à jour.")
    if input("Continuer ? (oui/non) ").strip().lower() != "oui":
        raise SetupError("Rien n'a été changé.")

    api = create_account(owner)
    check_account(api)
    write_urls(api, owner)
    print("Compte de l'API prêt, droits vérifiés.")

    password = read_demo_password()
    if password:
        engine = create_engine(owner)
        with Session(engine) as session, session.begin():
            seed(session, password, clinic_today())
        engine.dispose()
        print("Données de démonstration ajoutées.")
    print(f"Copier les deux lignes de {OUTPUT} dans Render, puis effacer ce fichier.")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        sys.exit(str(error))
    except psycopg.Error as error:
        sys.exit(f"PostgreSQL a refusé l'opération : {type(error).__name__}")
