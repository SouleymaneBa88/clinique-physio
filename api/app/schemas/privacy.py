"""Demandes liées à la vie privée (B-ADM-04) et registre des incidents (B-ADM-05), Loi 25."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from app.schemas.fields import StrictModel


def no_nul(value: str) -> str:
    # PostgreSQL refuse le caractère nul : mieux vaut un 422 clair qu'une erreur 500.
    if "\x00" in value:
        raise ValueError("Ce texte contient un caractère non autorisé")
    return value


def text(max_length: int, min_length: int = 1):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length),
        AfterValidator(no_nul),
    ]


RequestType = Literal["access", "deletion", "rectification"]
RequestStatus = Literal["received", "in_progress", "completed", "refused"]
RiskLevel = Literal["low", "medium", "high"]
DataCategory = Literal["identity", "contact", "health", "payment", "account"]


# Demandes du patient


class PrivacyRequestCreate(StrictModel):
    type: RequestType
    details: text(2000) | None = Field(
        default=None, description="Ce qu'il faut corriger ; obligatoire pour une rectification"
    )

    @model_validator(mode="after")
    def rectification_explained(self) -> "PrivacyRequestCreate":
        if self.type == "rectification" and not self.details:
            raise ValueError("Précisez ce qu'il faut corriger")
        return self


class PatientPrivacyRequest(BaseModel):
    id: uuid.UUID
    type: RequestType
    status: RequestStatus
    details: str | None
    requested_at: datetime
    due_at: datetime = Field(description="Réponse au plus tard 30 jours après la demande")
    completed_at: datetime | None
    response: str | None
    export_available: bool = Field(description="Export JSON prêt à télécharger")


class AdminPrivacyRequest(PatientPrivacyRequest):
    patient_id: uuid.UUID
    patient_name: str
    patient_email: str
    overdue: bool = Field(description="Ouverte après le délai de 30 jours")
    handled_by_email: str | None
    upcoming_appointments: int = Field(description="Rendez-vous à venir du patient")
    has_clinical_record: bool = Field(
        description="Rendez-vous, notes ou programmes à conserver avant toute suppression"
    )


class PrivacyDecision(StrictModel):
    status: Literal["in_progress", "completed", "refused"]
    response: text(4000) | None = Field(
        default=None, description="Réponse au patient ; obligatoire pour refuser ou rectifier"
    )


# Registre des incidents


class IncidentInput(StrictModel):
    occurred_at: datetime
    discovered_at: datetime
    description: text(4000, min_length=10)
    data_categories: list[DataCategory] = Field(min_length=1, max_length=5)
    people_affected: int | None = Field(default=None, ge=0, le=1_000_000)
    risk_level: RiskLevel
    measures: text(4000)
    cai_notified_at: datetime | None = None
    people_notified_at: datetime | None = None

    @model_validator(mode="after")
    def coherent_dates(self) -> "IncidentInput":
        now = datetime.now(UTC)
        dates = [
            self.occurred_at,
            self.discovered_at,
            self.cai_notified_at,
            self.people_notified_at,
        ]
        if any(d is not None and d.tzinfo is None for d in dates):
            raise ValueError("Indiquez le fuseau horaire de chaque date")
        if self.discovered_at < self.occurred_at:
            raise ValueError("L'incident est découvert après qu'il s'est produit")
        if any(d is not None and d > now for d in dates):
            raise ValueError("Une date du registre ne peut pas être dans le futur")
        self.data_categories = sorted(set(self.data_categories))
        return self


class IncidentEntry(BaseModel):
    id: uuid.UUID
    occurred_at: datetime
    discovered_at: datetime
    description: str
    data_categories: list[str]
    people_affected: int | None
    risk_level: RiskLevel
    measures: str
    cai_notified_at: datetime | None
    people_notified_at: datetime | None
    notice_pending: bool = Field(
        description="Risque élevé sans avis à la Commission ou aux personnes concernées"
    )
    recorded_by_email: str
    created_at: datetime
    updated_at: datetime | None
