"""Paiements et événements Stripe (B-BKG-04, ADR 0011). Aucune donnée de carte ici."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.schedule import sql_list
from app.models.types import CreatedAt, Timestamp, UuidPk

PAYMENT_TYPES = ("deposit", "balance", "refund", "fee")
PAYMENT_METHODS = ("stripe", "cash", "debit")
PAYMENT_STATUSES = ("pending", "succeeded", "failed")


class Payment(Base):
    """Un mouvement d'argent lié à un rendez-vous. Jamais supprimé : c'est une pièce comptable."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_cents > 0", name="amount_cents"),
        CheckConstraint(f"type IN ({sql_list(PAYMENT_TYPES)})", name="type"),
        CheckConstraint(f"method IN ({sql_list(PAYMENT_METHODS)})", name="method"),
        CheckConstraint(f"status IN ({sql_list(PAYMENT_STATUSES)})", name="status"),
        # Un paiement en personne est toujours saisi par quelqu'un de l'accueil.
        CheckConstraint("method = 'stripe' OR recorded_by IS NOT NULL", name="recorded_by"),
        # Un seul dépôt en cours ou payé par rendez-vous, même si deux demandes arrivent ensemble.
        Index(
            "uq_payments_deposit_per_appointment",
            "appointment_id",
            unique=True,
            postgresql_where=text("type = 'deposit' AND status IN ('pending', 'succeeded')"),
        ),
        # Un seul remboursement par rendez-vous : le dépôt ne se rend jamais deux fois.
        Index(
            "uq_payments_refund_per_appointment",
            "appointment_id",
            unique=True,
            postgresql_where=text("type = 'refund' AND status IN ('pending', 'succeeded')"),
        ),
    )

    id: Mapped[UuidPk]
    appointment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("appointments.id"), index=True)
    amount_cents: Mapped[int]
    type: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    # Session Stripe Checkout (cs_test_…) : relie le webhook au paiement.
    stripe_id: Mapped[str | None] = mapped_column(Text, unique=True)
    # Paiement Stripe (pi_…) du dépôt, noté par le webhook : c'est lui qu'on rembourse.
    stripe_payment_intent: Mapped[str | None] = mapped_column(Text, unique=True)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]


class PaymentEvent(Base):
    """Événement reçu de Stripe. L'identifiant unique empêche de le traiter deux fois."""

    __tablename__ = "payment_events"

    id: Mapped[UuidPk]
    stripe_event_id: Mapped[str] = mapped_column(Text, unique=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"), index=True)
    type: Mapped[str] = mapped_column(Text)
    received_at: Mapped[CreatedAt]
    processed_at: Mapped[Timestamp | None]
