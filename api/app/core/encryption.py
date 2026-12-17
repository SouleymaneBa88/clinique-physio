"""Chiffrement des champs sensibles avant leur écriture dans la base (AES-256-GCM)."""

import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings, parse_key
from app.core.errors import AppError

NONCE_BYTES = 12
# Premier octet de chaque valeur : permettra de reconnaître une future clé.
KEY_VERSION = b"\x01"


class EncryptionUnavailableError(AppError):
    status_code = 503
    code = "encryption_unavailable"
    message = "Fonction indisponible pour le moment"


def encrypt(text: str, context: str) -> bytes:
    """Chiffre un texte. Le contexte, par exemple « users.mfa_secret:<id> », est obligatoire
    au déchiffrement : une valeur copiée vers une autre ligne devient donc illisible.
    """
    nonce = secrets.token_bytes(NONCE_BYTES)
    return KEY_VERSION + nonce + _cipher().encrypt(nonce, text.encode(), context.encode())


def decrypt(value: bytes, context: str) -> str:
    nonce, content = value[1 : 1 + NONCE_BYTES], value[1 + NONCE_BYTES :]
    if value[:1] != KEY_VERSION:
        raise InvalidTag
    return _cipher().decrypt(nonce, content, context.encode()).decode()


def _cipher() -> AESGCM:
    key = get_settings().encryption_key
    if key is None:
        raise EncryptionUnavailableError
    return AESGCM(parse_key(key.get_secret_value()))
