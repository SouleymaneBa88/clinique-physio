from argon2 import PasswordHasher

# Argon2id, avec les paramètres recommandés par la bibliothèque (RFC 9106).
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)
