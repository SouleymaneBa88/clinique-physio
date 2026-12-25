"""Champs communs à toutes les requêtes : une seule règle de validation par type de donnée."""

import re
import unicodedata
from datetime import date
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    SecretStr,
    StringConstraints,
)


class StrictModel(BaseModel):
    """Base des corps de requête : un champ inconnu est refusé (422) au lieu d'être ignoré."""

    # Un champ inconnu, comme « role », est refusé au lieu d'être ignoré.
    model_config = ConfigDict(extra="forbid")


def check_name(value: str) -> str:
    """Accepte les lettres de toutes les langues, l'espace, l'apostrophe, le tiret et le point."""
    value = unicodedata.normalize("NFC", value)
    # Lettres de toutes les langues et leurs accents, espace, apostrophes, tiret et point.
    # Écarte aussi les caractères invisibles et le caractère nul, refusé par PostgreSQL.
    allowed = all(unicodedata.category(c)[0] in "LM" or c in " '’-." for c in value)
    if not allowed or not any(c.isalpha() for c in value):
        raise ValueError("Ce nom contient des caractères non autorisés")
    return value


def check_phone(value: str) -> str:
    """Accepte 10 à 15 chiffres, avec + et séparateurs ; renvoie les chiffres seuls."""
    digits = re.sub(r"[ ().-]", "", value)
    if not re.fullmatch(r"\+?\d{10,15}", digits, re.ASCII):
        raise ValueError("Numéro de téléphone invalide")
    return digits


def check_date_format(value: Any) -> Any:
    """Exige une date AAAA-MM-JJ ; refuse un nombre de secondes."""
    # Pydantic accepterait aussi un nombre de secondes.
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, re.ASCII):
        raise ValueError("La date doit être au format AAAA-MM-JJ")
    return value


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(check_name),
]
Phone = Annotated[str, StringConstraints(max_length=30), AfterValidator(check_phone)]
IsoDate = Annotated[date, BeforeValidator(check_date_format)]
# Les jetons créés par new_token() ont toujours cette forme.
Token = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{43}$")]


def check_secret_length(value: SecretStr) -> SecretStr:
    """Borne la longueur d'un mot de passe ou d'un jeton reçu."""
    if not 1 <= len(value.get_secret_value()) <= 256:
        raise ValueError("Longueur invalide")
    return value


# Taille bornée seulement : la politique ne s'applique qu'au choix d'un mot de passe.
BoundedPassword = Annotated[SecretStr, AfterValidator(check_secret_length)]
