"""Corps et réponses des routes d'identité et de vérification en deux étapes."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    Field,
    SecretStr,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.functional_validators import AfterValidator

from app.core.clinic_time import clinic_today
from app.core.passwords import password_problem
from app.schemas.fields import BoundedPassword, Email, IsoDate, Name, Phone, StrictModel, Token

MIN_AGE = 14
ClientApp = Literal["web", "mobile", "desktop"]


def require_consent(value: bool) -> bool:
    if not value:
        raise ValueError("La politique de confidentialité doit être acceptée")
    return value


class EmergencyContact(StrictModel):
    name: Name
    phone: Phone


class RegisterRequest(StrictModel):
    email: Email
    password: SecretStr
    first_name: Name
    last_name: Name
    date_of_birth: IsoDate
    phone: Phone
    language: Literal["fr", "en"] = "fr"
    emergency_contact: EmergencyContact | None = None
    accept_privacy_policy: Annotated[StrictBool, AfterValidator(require_consent)]
    accept_electronic_communications: StrictBool = False

    @field_validator("date_of_birth")
    @classmethod
    def check_age(cls, value: date) -> date:
        today = clinic_today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if not MIN_AGE <= age <= 120:
            raise ValueError(f"L'inscription en ligne est offerte à partir de {MIN_AGE} ans")
        return value

    @model_validator(mode="after")
    def check_password(self) -> Self:
        problem = password_problem(self.password.get_secret_value(), self.email)
        if problem:
            raise ValueError(problem)
        return self


class EmailRequest(StrictModel):
    email: Email


class VerifyEmailRequest(StrictModel):
    token: Token


class ResetPasswordRequest(StrictModel):
    token: Token
    # La politique est vérifiée par le service, qui connaît l'adresse du compte.
    password: BoundedPassword


class LoginRequest(StrictModel):
    email: Email
    password: BoundedPassword
    client_app: ClientApp


class RefreshRequest(StrictModel):
    """Corps utilisé par le mobile et le bureau ; le web envoie son témoin."""

    refresh_token: Token


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - type de jeton, pas un secret
    expires_in: int
    # Vrai tant que le second facteur attendu n'a pas été fourni.
    mfa_required: bool
    # Faux : l'application propose la configuration ; vrai : elle demande le code.
    mfa_configured: bool
    # Absent pour le web, qui le reçoit dans un témoin illisible par JavaScript.
    refresh_token: str | None = None


class AccountResponse(BaseModel):
    email: str
    first_name: str | None = Field(
        default=None, description="Prénom du patient ou du thérapeute ; vide pour les autres"
    )
    role: str
    language: str
    mfa_required: bool
    mfa_configured: bool


class MfaCodeRequest(StrictModel):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class MfaSetupResponse(BaseModel):
    # Montré une seule fois, pour l'application d'authentification.
    secret: str
    otpauth_uri: str


class MessageResponse(BaseModel):
    message: str
