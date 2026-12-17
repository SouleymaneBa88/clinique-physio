import hashlib
import secrets


def new_token() -> str:
    """Jeton aléatoire de 256 bits, impossible à deviner."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    # SHA-256 suffit : contrairement à un mot de passe, le jeton est déjà aléatoire.
    return hashlib.sha256(token.encode()).hexdigest()
