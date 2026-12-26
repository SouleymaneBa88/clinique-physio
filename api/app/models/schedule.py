"""Services, disponibilités, absences, salles et rendez-vous, avec l'historique de leurs
statuts."""

import uuid
from datetime import datetime, time

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.types import CreatedAt, Timestamp, UserFk, UuidPk

APPOINTMENT_STATUSES = (
    "held",
    "pending_payment",
    "confirmed",
    "checked_in",
    "completed",
    "cancelled_by_patient",
    "cancelled_by_clinic",
    "no_show",
    "expired",
)
# Un rendez-vous dans l'un de ces états libère sa plage.
RELEASED_STATUSES = ("cancelled_by_patient", "cancelled_by_clinic", "no_show", "expired")
# En attente du dépôt : la plage est bloquée jusqu'à hold_expires_at, puis se libère.
AWAITING_PAYMENT_STATUSES = ("held", "pending_payment")


def sql_list(values: tuple[str, ...]) -> str:
    """Liste SQL entre apostrophes, pour les contraintes CHECK des statuts."""
    return ", ".join(f"'{value}'" for value in values)


def valid_period(column: str) -> str:
    """Période non vide, début inclus et fin exclue, avec deux bornes."""
    return (
        f"NOT isempty({column}) AND lower_inc({column}) AND NOT upper_inc({column}) "
        f"AND NOT lower_inf({column}) AND NOT upper_inf({column})"
    )


class Service(Base):
    """Soin offert : nom en deux langues, durée (30, 45 ou 60 min), prix et dépôt en cents.
    Désactivé plutôt que supprimé une fois réservé.
    """

    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_min IN (30, 45, 60)", name="duration_min"),
        CheckConstraint("price_cents >= 0", name="price_cents"),
        CheckConstraint("deposit_cents BETWEEN 0 AND price_cents", name="deposit_cents"),
    )

    id: Mapped[UuidPk]
    name_fr: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    description_fr: Mapped[str] = mapped_column(Text)
    description_en: Mapped[str] = mapped_column(Text)
    duration_min: Mapped[int]
    price_cents: Mapped[int]
    deposit_cents: Mapped[int]
    is_initial_evaluation: Mapped[bool] = mapped_column(server_default=text("false"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class TherapistService(Base):
    """Services qu'un thérapeute offre (table d'association)."""

    __tablename__ = "therapist_services"

    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), primary_key=True)
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id"), primary_key=True, index=True
    )


class AvailabilityRule(Base):
    """Horaire hebdomadaire, en heure locale de Montréal."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday"),
        CheckConstraint("end_time > start_time", name="end_time"),
    )

    id: Mapped[UuidPk]
    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), index=True)
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time]
    end_time: Mapped[time]


class AvailabilityException(Base):
    """Période où le thérapeute n'est pas disponible."""

    __tablename__ = "availability_exceptions"
    __table_args__ = (CheckConstraint(valid_period("during"), name="during"),)

    id: Mapped[UuidPk]
    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), index=True)
    during: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)
    reason: Mapped[str | None] = mapped_column(Text)


class Room(Base):
    """Salle de traitement. Désactivée plutôt que supprimée une fois réservée."""

    __tablename__ = "rooms"

    id: Mapped[UuidPk]
    name: Mapped[str] = mapped_column(Text, unique=True)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class Appointment(Base):
    """Rendez-vous : patient, thérapeute, service, salle facultative et période (during,
    tstzrange en UTC).

    Deux contraintes d'exclusion empêchent qu'un même thérapeute ou une même salle ait deux
    rendez-vous actifs qui se chevauchent (ADR 0001). Le prix et le dépôt sont copiés du
    service au moment de réserver. hold_expires_at borne la retenue et le paiement.
    """

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(f"status IN ({sql_list(APPOINTMENT_STATUSES)})", name="status"),
        CheckConstraint(valid_period("during"), name="during"),
        CheckConstraint("status <> 'held' OR hold_expires_at IS NOT NULL", name="hold_expires_at"),
        CheckConstraint(
            "status <> 'pending_payment' OR hold_expires_at IS NOT NULL",
            name="payment_expires_at",
        ),
        CheckConstraint("price_cents >= 0", name="price_cents"),
        CheckConstraint("deposit_cents BETWEEN 0 AND price_cents", name="deposit_cents"),
        # Deux rendez-vous actifs ne peuvent partager ni un thérapeute ni une salle
        # au même moment, même si deux demandes arrivent ensemble (décision 0001).
        ExcludeConstraint(
            ("therapist_id", "="),
            ("during", "&&"),
            name="ex_appointments_therapist_during",
            using="gist",
            where=text(f"status NOT IN ({sql_list(RELEASED_STATUSES)})"),
        ),
        ExcludeConstraint(
            ("room_id", "="),
            ("during", "&&"),
            name="ex_appointments_room_during",
            using="gist",
            where=text(f"status NOT IN ({sql_list(RELEASED_STATUSES)})"),
        ),
    )

    id: Mapped[UuidPk]
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patients.id"), index=True)
    therapist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("therapists.id"), index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("services.id"))
    room_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rooms.id"))
    during: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)
    status: Mapped[str] = mapped_column(Text)
    hold_expires_at: Mapped[Timestamp | None]
    # Copiés du service : un changement de tarif ne touche pas les réservations faites.
    price_cents: Mapped[int]
    deposit_cents: Mapped[int]
    created_by: Mapped[UserFk]
    created_at: Mapped[CreatedAt]


class AppointmentStatusHistory(Base):
    """Historique des changements d'état d'un rendez-vous, écrit par un déclencheur avec l'auteur
    du changement (ADR 0009).
    """

    __tablename__ = "appointment_status_history"
    __table_args__ = (
        CheckConstraint(f"from_status IN ({sql_list(APPOINTMENT_STATUSES)})", name="from_status"),
        CheckConstraint(f"to_status IN ({sql_list(APPOINTMENT_STATUSES)})", name="to_status"),
    )

    id: Mapped[UuidPk]
    appointment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("appointments.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text)
    # Vide quand le système agit seul, par exemple à l'expiration d'une retenue.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]
