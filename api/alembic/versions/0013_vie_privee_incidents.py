"""Demandes liées à la vie privée et registre des incidents (B-ADM-04, B-ADM-05, Loi 25)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incident_register",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "data_categories", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("people_affected", sa.Integer(), nullable=True),
        sa.Column("risk_level", sa.Text(), nullable=False),
        sa.Column("measures", sa.Text(), nullable=False),
        sa.Column("cai_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("people_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "risk_level IN ('low', 'medium', 'high')", name=op.f("ck_incident_register_risk_level")
        ),
        sa.CheckConstraint(
            "discovered_at >= occurred_at", name=op.f("ck_incident_register_discovered_at")
        ),
        sa.CheckConstraint(
            "people_affected IS NULL OR people_affected >= 0",
            name=op.f("ck_incident_register_people_affected"),
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"], ["users.id"], name=op.f("fk_incident_register_recorded_by")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_incident_register")),
    )
    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="received", nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("handled_by", sa.Uuid(), nullable=True),
        sa.Column("response", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(status IN ('completed', 'refused')) = (completed_at IS NOT NULL)",
            name=op.f("ck_privacy_requests_completed_at"),
        ),
        sa.CheckConstraint(
            "status IN ('received', 'in_progress', 'completed', 'refused')",
            name=op.f("ck_privacy_requests_status"),
        ),
        sa.CheckConstraint(
            "type IN ('access', 'deletion', 'rectification')", name=op.f("ck_privacy_requests_type")
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"], ["users.id"], name=op.f("fk_privacy_requests_handled_by")
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["patients.id"], name=op.f("fk_privacy_requests_patient_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_privacy_requests")),
    )
    op.create_index(
        op.f("ix_privacy_requests_patient_id"), "privacy_requests", ["patient_id"], unique=False
    )
    # L'API traite les demandes ; aucune n'est jamais effacée.
    op.execute("GRANT SELECT, INSERT, UPDATE ON privacy_requests TO clinique_api")
    # Le registre se complète, il ne se vide pas : aucune permission DELETE.
    op.execute("GRANT SELECT, INSERT, UPDATE ON incident_register TO clinique_api")
    op.create_index(
        "uq_privacy_requests_open",
        "privacy_requests",
        ["patient_id", "type"],
        unique=True,
        postgresql_where=sa.text("status IN ('received', 'in_progress')"),
    )


def downgrade() -> None:
    op.execute("REVOKE ALL ON privacy_requests, incident_register FROM clinique_api")
    op.drop_index(
        "uq_privacy_requests_open",
        table_name="privacy_requests",
        postgresql_where=sa.text("status IN ('received', 'in_progress')"),
    )
    op.drop_index(op.f("ix_privacy_requests_patient_id"), table_name="privacy_requests")
    op.drop_table("privacy_requests")
    op.drop_table("incident_register")
