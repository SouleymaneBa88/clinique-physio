"""Garde le paiement Stripe du dépôt et interdit un second remboursement (B-BKG-06)."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Paiement Stripe (pi_…) du dépôt, noté par le webhook : c'est lui qu'on rembourse.
    op.add_column("payments", sa.Column("stripe_payment_intent", sa.Text(), nullable=True))
    op.create_unique_constraint(
        op.f("uq_payments_stripe_payment_intent"), "payments", ["stripe_payment_intent"]
    )
    # Un seul remboursement en cours ou fait par rendez-vous, même sous deux demandes simultanées.
    op.create_index(
        "uq_payments_refund_per_appointment",
        "payments",
        ["appointment_id"],
        unique=True,
        postgresql_where=sa.text("type = 'refund' AND status IN ('pending', 'succeeded')"),
    )


def downgrade() -> None:
    op.drop_index("uq_payments_refund_per_appointment", table_name="payments")
    op.drop_constraint(op.f("uq_payments_stripe_payment_intent"), "payments", type_="unique")
    op.drop_column("payments", "stripe_payment_intent")
