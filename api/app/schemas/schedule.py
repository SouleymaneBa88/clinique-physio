"""Rendez-vous, plages libres et horaires."""

import uuid
from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.availability import ClinicDatetime
from app.schemas.fields import StrictModel


class DeskAppointment(BaseModel):
    """Ligne de l'horaire de l'accueil : aucune information clinique."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    patient_id: uuid.UUID
    patient_name: str
    patient_phone: str
    therapist_id: uuid.UUID
    therapist_name: str
    service_name_fr: str
    service_name_en: str
    room: str | None
    deposit_cents: int
    deposit_due_at_arrival: bool = Field(
        description="Réservé par l'accueil : le dépôt se paie à l'arrivée (RA-B-02)"
    )


class DeskSchedule(BaseModel):
    """Réponse de GET /desk/schedule : rendez-vous d'une journée pour l'accueil."""

    date: date
    appointments: list[DeskAppointment]


class PatientAppointment(BaseModel):
    """Rendez-vous tel que le patient le voit."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    therapist_id: uuid.UUID
    therapist_name: str
    service_id: uuid.UUID
    service_name_fr: str
    service_name_en: str
    price_cents: int
    deposit_cents: int
    deposit_paid_cents: int = Field(description="Dépôt payé en ligne ; 0 s'il se paie à l'arrivée")
    free_change_until: ClinicDatetime = Field(
        description="Report ou annulation sans frais jusqu'à cet instant : 24 h avant le début"
    )
    can_change: bool = Field(description="Confirmé et pas encore commencé : annulable en ligne")
    receipt_available: bool = Field(
        default=False, description="Terminé : le reçu se télécharge sur /me/receipts/{id}.pdf"
    )


class CancelResult(BaseModel):
    """Annulation faite par le patient, et ce qu'il advient de son dépôt (RA-B-03)."""

    status: Literal["cancelled_by_patient"]
    deposit: Literal["none", "refunded", "kept"] = Field(
        description="`none` : rien de payé en ligne ; `kept` : moins de 24 h, frais d'annulation"
    )
    refund_cents: int


class HoldRequest(StrictModel):
    """Corps de POST /appointments/hold : service, plage et thérapeute (facultatif : le premier
    libre).
    """

    service_id: uuid.UUID
    therapist_id: uuid.UUID | None = Field(
        default=None, description="Vide : premier thérapeute disponible à cette heure"
    )
    start: AwareDatetime = Field(description="Début d'une plage donnée par /availability")


class HeldAppointment(BaseModel):
    """Rendez-vous retenu, avec l'heure où la retenue expire."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    hold_expires_at: ClinicDatetime
    therapist_id: uuid.UUID
    service_id: uuid.UUID
    price_cents: int
    deposit_cents: int


class PaymentStarted(BaseModel):
    """De quoi afficher le champ carte de Stripe, ou l'état du paiement."""

    status: Literal["pending_payment", "confirmed"] = Field(
        description="`confirmed` : dépôt payé, ou aucun dépôt demandé"
    )
    client_secret: str | None = Field(
        description="Secret du paiement Stripe, pour le champ carte ; vide une fois confirmé"
    )
    publishable_key: str | None = Field(description="Clé publique Stripe, en mode test")
    pay_until: ClinicDatetime | None = Field(
        description="Fin des 10 minutes de la retenue : le champ carte se ferme"
    )


class TherapistAppointment(BaseModel):
    """Ligne de son propre horaire."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    patient_id: uuid.UUID
    patient_name: str
    service_name_fr: str
    service_name_en: str
    room: str | None


class TherapistSchedule(BaseModel):
    """Réponse de GET /therapist/schedule : rendez-vous d'une journée du thérapeute."""

    date: date
    appointments: list[TherapistAppointment]


class PatientVisit(BaseModel):
    """Rendez-vous de l'historique d'un patient, avec n'importe quel thérapeute."""

    id: uuid.UUID
    start: ClinicDatetime
    end: ClinicDatetime
    status: str
    therapist_id: uuid.UUID
    therapist_name: str
    service_name_fr: str
    service_name_en: str
    mine: bool = Field(description="Rendez-vous du thérapeute connecté : lui seul en écrit la note")


class DeskBookingRequest(HoldRequest):
    """Corps de POST /desk/appointments : réservation au téléphone pour un patient."""

    patient_id: uuid.UUID


class RescheduleRequest(StrictModel):
    """Corps des reports : nouvelle plage, et thérapeute facultatif."""

    start: AwareDatetime = Field(description="Début d'une plage donnée par /availability")
    therapist_id: uuid.UUID | None = Field(default=None, description="Vide : le même thérapeute")


class CancelRequest(StrictModel):
    """Corps de l'annulation par l'accueil : qui l'a demandée (patient ou clinique)."""

    requested_by: Literal["patient", "clinic"] = Field(
        description="Le patient a appelé pour annuler, ou la clinique annule"
    )


class DeskPatient(BaseModel):
    """Fiche administrative : aucune information clinique."""

    id: uuid.UUID
    first_name: str
    last_name: str
    date_of_birth: date
    phone: str
    email: str
