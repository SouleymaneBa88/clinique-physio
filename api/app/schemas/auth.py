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
    """Refuse une inscription sans acceptation de la politique de confidentialité."""
    if not value:
        raise ValueError("La politique de confidentialité doit être acceptée")
    return value


class EmergencyContact(StrictModel):
    """Personne à joindre en cas d'urgence ; enregistrée chiffrée."""

    name: Name
    phone: Phone


class RegisterRequest(StrictModel):
    """Corps de POST /auth/register : compte patient, profil et consentements."""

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
        """Refuse un âge hors de MIN_AGE à 120 ans, calculé à la date de Montréal."""
        today = clinic_today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if not MIN_AGE <= age <= 120:
            raise ValueError(f"L'inscription en ligne est offerte à partir de {MIN_AGE} ans")
        return value

    @model_validator(mode="after")
    def check_password(self) -> Self:
        """Applique les règles de mot de passe (longueur, mots courants, courriel dans le mot de
        passe).
        """
        problem = password_problem(self.password.get_secret_value(), self.email)
        if problem:
            raise ValueError(problem)
        return self


class EmailRequest(StrictModel):
    """Corps des demandes de lien par courriel (mot de passe oublié, nouveau lien de
    vérification).
    """

    email: Email


class VerifyEmailRequest(StrictModel):
    """Corps de POST /auth/verify-email : le jeton reçu par courriel."""

    token: Token


class ResetPasswordRequest(StrictModel):
    """Corps de POST /auth/reset-password : le jeton reçu par courriel et le nouveau mot de
    passe.
    """

    token: Token
    # La politique est vérifiée par le service, qui connaît l'adresse du compte.
    password: BoundedPassword


class LoginRequest(StrictModel):
    """Corps de POST /auth/login. client_app (web, mobile, desktop) décide où va le jeton de
    rafraîchissement.
    """

    email: Email
    password: BoundedPassword
    client_app: ClientApp


class RefreshRequest(StrictModel):
    """Corps utilisé par le mobile et le bureau ; le web envoie son témoin."""

    refresh_token: Token


class TokenResponse(BaseModel):
    """Réponse de connexion et de rafraîchissement. refresh_token n'est rempli que pour le mobile
    et le bureau.
    """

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
    """Réponse de GET /auth/me."""

    email: str
    first_name: str | None = Field(
        default=None, description="Prénom du patient ou du thérapeute ; vide pour les autres"
    )
    role: str
    language: str
    mfa_required: bool
    mfa_configured: bool


class MfaCodeRequest(StrictModel):
    """Code à 6 chiffres de l'application d'authentification."""

    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class MfaSetupResponse(BaseModel):
    """Secret TOTP et adresse otpauth://, affichée en code QR par le site et le bureau."""

    # Montré une seule fois, pour l'application d'authentification.
    secret: str
    otpauth_uri: str


class MessageResponse(BaseModel):
    """Réponse qui ne contient qu'un message à afficher."""

    message: str
