import re
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.clinic_time import clinic_today
from app.core.passwords import password_problem

MIN_AGE = 14
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Token = Annotated[str, StringConstraints(min_length=20, max_length=100)]


class StrictModel(BaseModel):
    # Un champ inconnu, comme « role », est refusé au lieu d'être ignoré.
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    email: EmailStr
    password: SecretStr
    first_name: Name
    last_name: Name
    date_of_birth: date
    phone: str
    language: Literal["fr", "en"] = "fr"
    accept_privacy_policy: Literal[True]
    accept_electronic_communications: bool = False

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        digits = re.sub(r"[\s().-]", "", value)
        if not re.fullmatch(r"\+?\d{10,15}", digits, re.ASCII):
            raise ValueError("Numéro de téléphone invalide")
        return digits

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
    email: EmailStr


class VerifyEmailRequest(StrictModel):
    token: Token


class MessageResponse(BaseModel):
    message: str
