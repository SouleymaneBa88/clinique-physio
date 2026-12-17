from argon2 import PasswordHasher

from app.core.passwords import hash_password


def test_password_is_hashed_with_argon2id():
    first = hash_password("mot-de-passe-de-test")
    second = hash_password("mot-de-passe-de-test")

    assert first.startswith("$argon2id$")
    assert first != second
    assert PasswordHasher().verify(first, "mot-de-passe-de-test")
