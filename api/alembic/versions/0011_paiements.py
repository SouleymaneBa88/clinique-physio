"""Crée les paiements et les événements Stripe ; un paiement en attente expire (ADR 0011)."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("appointment_id", sa.Uuid(), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column("stripe_id", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("amount_cents > 0", name=op.f("ck_payments_amount_cents")),
        sa.CheckConstraint(
            "type IN ('deposit', 'balance', 'refund', 'fee')", name=op.f("ck_payments_type")
        ),
        sa.CheckConstraint(
            "method IN ('stripe', 'cash', 'debit')", name=op.f("ck_payments_method")
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'succeeded', 'failed')", name=op.f("ck_payments_status")
        ),
        sa.CheckConstraint(
            "method = 'stripe' OR recorded_by IS NOT NULL", name=op.f("ck_payments_recorded_by")
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"], ["appointments.id"], name=op.f("fk_payments_appointment_id")
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"], ["users.id"], name=op.f("fk_payments_recorded_by")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
        sa.UniqueConstraint("stripe_id", name=op.f("uq_payments_stripe_id")),
    )
    op.create_index(
        op.f("ix_payments_appointment_id"), "payments", ["appointment_id"], unique=False
    )
    op.create_index(
        "uq_payments_deposit_per_appointment",
        "payments",
        ["appointment_id"],
        unique=True,
        postgresql_where=sa.text("type = 'deposit' AND status IN ('pending', 'succeeded')"),
    )
    op.create_table(
        "payment_events",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("stripe_event_id", sa.Text(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=True),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payments.id"], name=op.f("fk_payment_events_payment_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment_events")),
        sa.UniqueConstraint("stripe_event_id", name=op.f("uq_payment_events_stripe_event_id")),
    )
    op.create_index(
        op.f("ix_payment_events_payment_id"), "payment_events", ["payment_id"], unique=False
    )
    # Un rendez-vous en attente de paiement a toujours une échéance : il ne bloque jamais
    # sa plage indéfiniment. Aucune route n'en créait ; une ligne éventuelle est libérée.
    op.execute(
        "UPDATE appointments SET status = 'expired' "
        "WHERE status = 'pending_payment' AND hold_expires_at IS NULL"
    )
    op.create_check_constraint(
        op.f("ck_appointments_payment_expires_at"),
        "appointments",
        "status <> 'pending_payment' OR hold_expires_at IS NOT NULL",
    )
    # Pièces comptables : jamais supprimées par l'API.
    op.execute("GRANT SELECT, INSERT, UPDATE ON payments, payment_events TO clinique_api")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_appointments_payment_expires_at"), "appointments", type_="check")
    op.drop_index(op.f("ix_payment_events_payment_id"), table_name="payment_events")
    op.drop_table("payment_events")
    op.drop_index("uq_payments_deposit_per_appointment", table_name="payments")
    op.drop_index(op.f("ix_payments_appointment_id"), table_name="payments")
    op.drop_table("payments")
