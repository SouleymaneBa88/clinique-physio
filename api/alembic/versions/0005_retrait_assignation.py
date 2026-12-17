"""Permet à l'API de retirer une assignation de soins.

Le journal d'audit garde la trace de l'assignation et de son retrait.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT DELETE ON care_assignments TO clinique_api")


def downgrade() -> None:
    op.execute("REVOKE DELETE ON care_assignments FROM clinique_api")
