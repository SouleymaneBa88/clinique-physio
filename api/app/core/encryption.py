"""Chiffrement des champs sensibles avant leur écriture dans la base (AES-256-GCM)."""

import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings, parse_key
from app.core.errors import AppError

NONCE_BYTES = 12
# Premier octet de chaque valeur : le format, pour pouvoir le faire évoluer.
KEY_VERSION = b"\x01"


class EncryptionUnavailableError(AppError):
    """Aucune clé de chiffrement configurée : la fonction qui en dépend répond 503."""

    status_code = 503
    code = "encryption_unavailable"
    message = "Fonction indisponible pour le moment"


def encrypt(text: str, context: str) -> bytes:
    """Chiffre un texte avec la clé actuelle. Le contexte, par exemple
    « users.mfa_secret:<id> », est obligatoire au déchiffrement : une valeur copiée vers
    une autre ligne devient donc illisible.
    """
    nonce = secrets.token_bytes(NONCE_BYTES)
    return KEY_VERSION + nonce + _ciphers()[0].encrypt(nonce, text.encode(), context.encode())


def decrypt(value: bytes, context: str) -> str:
    """Déchiffre avec la clé actuelle, puis avec l'ancienne pendant une rotation."""
    for cipher in _ciphers():
        try:
            return _open(cipher, value, context)
        except InvalidTag:
            continue
    raise InvalidTag


def reencrypt(value: bytes, context: str) -> bytes | None:
    """Nouvelle valeur si `value` a été chiffrée avec l'ancienne clé, None si elle est à jour.

    Lève InvalidTag si aucune clé connue ne la déchiffre.
    """
    current, *older = _ciphers()
    try:
        _open(current, value, context)
        return None
    except InvalidTag:
        pass
    for cipher in older:
        try:
            return encrypt(_open(cipher, value, context), context)
        except InvalidTag:
            continue
    raise InvalidTag


def _open(cipher: AESGCM, value: bytes, context: str) -> str:
    """Déchiffre une valeur (version, nonce, contenu) avec une clé ; lève InvalidTag si la clé,
    le contexte ou la valeur ne correspondent pas.
    """
    if value[:1] != KEY_VERSION:
        raise InvalidTag
    nonce, content = value[1 : 1 + NONCE_BYTES], value[1 + NONCE_BYTES :]
    return cipher.decrypt(nonce, content, context.encode()).decode()


def _ciphers() -> list[AESGCM]:
    """La clé actuelle d'abord, puis l'ancienne s'il y en a une."""
    settings = get_settings()
    if settings.encryption_key is None:
        raise EncryptionUnavailableError
    keys = [settings.encryption_key, settings.encryption_key_previous]
    return [AESGCM(parse_key(key.get_secret_value())) for key in keys if key is not None]
