from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher

MIN_LENGTH = 12
# Limite le travail demandé au serveur par un mot de passe démesuré.
MAX_LENGTH = 128

# Argon2id, avec les paramètres recommandés par la bibliothèque (RFC 9106).
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache
def common_passwords() -> frozenset[str]:
    lines = Path(__file__).with_name("common_passwords.txt").read_text("utf-8").splitlines()
    return frozenset(line for line in lines if not line.startswith("#"))


def password_problem(password: str, email: str) -> str | None:
    """Raison du refus d'un mot de passe, ou None s'il convient."""
    lowered = password.lower()
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        return f"Le mot de passe doit contenir de {MIN_LENGTH} à {MAX_LENGTH} caractères"
    if lowered in common_passwords() or len(set(lowered)) < 5:
        return "Ce mot de passe est trop courant"
    name = email.split("@")[0].lower()
    # Un nom d'une ou deux lettres se retrouve par hasard dans presque tout mot de passe.
    if len(name) >= 4 and name in lowered:
        return "Le mot de passe ne doit pas contenir l'adresse courriel"
    return None
