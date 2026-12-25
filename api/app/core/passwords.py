"""Mots de passe : règles de longueur et hachage Argon2id, à débit borné."""

import threading
import unicodedata
from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 12
# Limite le travail demandé au serveur par un mot de passe démesuré.
MAX_LENGTH = 128

# Argon2id, avec les paramètres recommandés par la bibliothèque (RFC 9106).
_hasher = PasswordHasher()
# Chaque calcul occupe 64 Mio : sans limite, quelques dizaines de connexions
# simultanées épuiseraient les 512 Mo du serveur.
_slots = threading.BoundedSemaphore(2)
# Calculée au démarrage, pour que même la première tentative dure autant que les autres.
_UNKNOWN_ACCOUNT_HASH = _hasher.hash("aucun compte ne porte ce mot de passe")


def normalize(password: str) -> str:
    """« é » s'écrit avec un ou deux caractères selon l'appareil : une seule forme est gardée."""
    return unicodedata.normalize("NFKC", password)


def hash_password(password: str) -> str:
    """Empreinte Argon2id du mot de passe normalisé ; un sémaphore borne les calculs simultanés."""
    with _slots:
        return _hasher.hash(normalize(password))


def verify_password(password: str, password_hash: str | None) -> bool:
    """Vérifie un mot de passe, avec la même durée si le compte n'existe pas."""
    expected = password_hash or _UNKNOWN_ACCOUNT_HASH
    try:
        with _slots:
            _hasher.verify(expected, normalize(password))
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


@lru_cache
def common_passwords() -> frozenset[str]:
    """Mots de passe trop courants, refusés à l'inscription et au changement."""
    lines = Path(__file__).with_name("common_passwords.txt").read_text("utf-8").splitlines()
    return frozenset(line for line in lines if not line.startswith("#"))


def password_problem(password: str, email: str) -> str | None:
    """Raison du refus d'un mot de passe, ou None s'il convient."""
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        return f"Le mot de passe doit contenir de {MIN_LENGTH} à {MAX_LENGTH} caractères"
    lowered = normalize(password).lower()
    if lowered in common_passwords() or len(set(lowered)) < 5:
        return "Ce mot de passe est trop courant"
    name = email.split("@")[0].lower()
    # Un nom d'une ou deux lettres se retrouve par hasard dans presque tout mot de passe.
    if len(name) >= 4 and name in lowered:
        return "Le mot de passe ne doit pas contenir l'adresse courriel"
    return None
