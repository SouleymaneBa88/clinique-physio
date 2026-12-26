"""Services et thérapeutes présentés au public."""

import uuid

from pydantic import BaseModel, ConfigDict


class ServiceItem(BaseModel):
    """Service public, tel que le site l'affiche."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name_fr: str
    name_en: str
    description_fr: str
    description_en: str
    duration_min: int
    price_cents: int
    deposit_cents: int
    is_initial_evaluation: bool


class TherapistItem(BaseModel):
    """Profil public : ni courriel, ni numéro de permis, ni identifiant de compte."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    profession: str
    specialties: list[str]
    languages: list[str]
    bio_fr: str | None
    bio_en: str | None
    photo_url: str | None
