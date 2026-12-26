"""Administration de la clinique : services, salles et personnel (B-ADM-01)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.fields import Email, Name, StrictModel

Text100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text1000 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
# Numéro de permis fictif, comme « 12-345 » ou « FICTIF-0001 ».
Licence = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{1,29}$"
    ),
]
Specialty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

StaffRole = Literal["therapist", "receptionist", "admin"]
Language = Literal["fr", "en"]
Profession = Literal["physiotherapist", "rehabilitation_therapist"]


class ServiceInput(StrictModel):
    """Corps de POST et PUT /admin/services : un service de la clinique, en français et en
    anglais.
    """

    name_fr: Text100
    name_en: Text100
    description_fr: Text1000
    description_en: Text1000
    duration_min: Literal[30, 45, 60]
    price_cents: int = Field(ge=0, le=100_000)
    deposit_cents: int = Field(ge=0)
    is_initial_evaluation: bool = False
    is_active: bool = True

    @model_validator(mode="after")
    def deposit_within_price(self) -> "ServiceInput":
        """Refuse un dépôt plus élevé que le prix."""
        if self.deposit_cents > self.price_cents:
            raise ValueError("Le dépôt ne peut pas dépasser le prix")
        return self


class AdminService(BaseModel):
    """Service vu par l'administration ; in_use dit s'il a déjà été réservé (il ne peut alors
    qu'être désactivé).
    """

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
    is_active: bool
    in_use: bool = Field(description="Déjà réservé : il ne peut plus qu'être désactivé")


class RoomInput(StrictModel):
    """Corps de POST et PUT /admin/rooms."""

    name: Text100
    is_active: bool = True


class AdminRoom(BaseModel):
    """Salle vue par l'administration ; in_use dit si elle a déjà servi."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool
    in_use: bool


class Removal(BaseModel):
    """Ce qu'est devenu un service ou une salle qu'on a voulu supprimer."""

    outcome: Literal["deleted", "deactivated"]


class TherapistProfileInput(StrictModel):
    """Profil d'un thérapeute saisi par l'administration, avec les services qu'il offre."""

    first_name: Name
    last_name: Name
    profession: Profession
    licence_number: Licence
    specialties: list[Specialty] = Field(default_factory=list, max_length=10)
    languages: list[Language] = Field(min_length=1, max_length=2)
    bio_fr: OptionalText | None = None
    bio_en: OptionalText | None = None
    service_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)


class StaffCreate(StrictModel):
    """Corps de POST /admin/staff : nouveau compte du personnel, invité par courriel."""

    email: Email
    role: StaffRole
    language: Language = "fr"
    therapist: TherapistProfileInput | None = None

    @model_validator(mode="after")
    def profile_for_therapists_only(self) -> "StaffCreate":
        """Exige un profil de thérapeute pour le rôle therapist, et l'interdit pour les autres
        rôles.
        """
        if (self.role == "therapist") != (self.therapist is not None):
            raise ValueError("Un profil de thérapeute est requis pour ce rôle, et seulement lui")
        return self


class StaffUpdate(StrictModel):
    """Corps de PUT /admin/staff/{id} : rôle, langue, activation et profil de thérapeute."""

    role: StaffRole
    language: Language
    is_active: bool
    therapist: TherapistProfileInput | None = None


class TherapistProfile(BaseModel):
    """Profil d'un thérapeute tel que l'administration le voit."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    profession: str
    licence_number: str
    specialties: list[str]
    languages: list[str]
    bio_fr: str | None
    bio_en: str | None
    service_ids: list[uuid.UUID]


class StaffMember(BaseModel):
    """Compte du personnel vu par l'administration : état de l'invitation et de la MFA, dernière
    connexion, rendez-vous à venir.
    """

    id: uuid.UUID
    email: str
    role: str
    language: str
    is_active: bool
    # Mot de passe choisi depuis le lien d'invitation.
    activated: bool
    mfa_enabled: bool
    last_login_at: datetime | None
    created_at: datetime
    # Rendez-vous à venir d'un thérapeute : à replacer avant de désactiver son compte.
    upcoming_appointments: int
    therapist: TherapistProfile | None
