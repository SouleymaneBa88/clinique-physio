"""Crée les tables de l'agenda et bloque les doubles réservations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rooms",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rooms")),
        sa.UniqueConstraint("name", name=op.f("uq_rooms_name")),
    )
    op.create_table(
        "services",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name_fr", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("description_fr", sa.Text(), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("deposit_cents", sa.Integer(), nullable=False),
        sa.Column(
            "is_initial_evaluation", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint(
            "deposit_cents BETWEEN 0 AND price_cents", name=op.f("ck_services_deposit_cents")
        ),
        sa.CheckConstraint("duration_min IN (30, 45, 60)", name=op.f("ck_services_duration_min")),
        sa.CheckConstraint("price_cents >= 0", name=op.f("ck_services_price_cents")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_services")),
    )
    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=True),
        sa.Column("during", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("hold_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("deposit_cents", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.column("room_id"), "="),
            (sa.column("during"), "&&"),
            where=sa.text(
                "status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired')"
            ),
            using="gist",
            name="ex_appointments_room_during",
        ),
        postgresql.ExcludeConstraint(
            (sa.column("therapist_id"), "="),
            (sa.column("during"), "&&"),
            where=sa.text(
                "status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired')"
            ),
            using="gist",
            name="ex_appointments_therapist_during",
        ),
        sa.CheckConstraint(
            "status <> 'held' OR hold_expires_at IS NOT NULL",
            name=op.f("ck_appointments_hold_expires_at"),
        ),
        sa.CheckConstraint(
            "status IN ('held', 'pending_payment', 'confirmed', 'checked_in', 'completed', 'cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired')",
            name=op.f("ck_appointments_status"),
        ),
        sa.CheckConstraint(
            "NOT isempty(during) AND lower_inc(during) AND NOT upper_inc(during) AND NOT lower_inf(during) AND NOT upper_inf(during)",
            name=op.f("ck_appointments_during"),
        ),
        sa.CheckConstraint(
            "deposit_cents BETWEEN 0 AND price_cents", name=op.f("ck_appointments_deposit_cents")
        ),
        sa.CheckConstraint("price_cents >= 0", name=op.f("ck_appointments_price_cents")),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_appointments_created_by")
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["patients.id"], name=op.f("fk_appointments_patient_id")
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name=op.f("fk_appointments_room_id")),
        sa.ForeignKeyConstraint(
            ["service_id"], ["services.id"], name=op.f("fk_appointments_service_id")
        ),
        sa.ForeignKeyConstraint(
            ["therapist_id"], ["therapists.id"], name=op.f("fk_appointments_therapist_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_appointments")),
    )
    op.create_index(
        op.f("ix_appointments_patient_id"), "appointments", ["patient_id"], unique=False
    )
    op.create_index(
        op.f("ix_appointments_therapist_id"), "appointments", ["therapist_id"], unique=False
    )
    op.create_table(
        "availability_exceptions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("during", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "NOT isempty(during) AND lower_inc(during) AND NOT upper_inc(during) AND NOT lower_inf(during) AND NOT upper_inf(during)",
            name=op.f("ck_availability_exceptions_during"),
        ),
        sa.ForeignKeyConstraint(
            ["therapist_id"],
            ["therapists.id"],
            name=op.f("fk_availability_exceptions_therapist_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_availability_exceptions")),
    )
    op.create_index(
        op.f("ix_availability_exceptions_therapist_id"),
        "availability_exceptions",
        ["therapist_id"],
        unique=False,
    )
    op.create_table(
        "availability_rules",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint("end_time > start_time", name=op.f("ck_availability_rules_end_time")),
        sa.CheckConstraint("weekday BETWEEN 1 AND 7", name=op.f("ck_availability_rules_weekday")),
        sa.ForeignKeyConstraint(
            ["therapist_id"], ["therapists.id"], name=op.f("fk_availability_rules_therapist_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_availability_rules")),
    )
    op.create_index(
        op.f("ix_availability_rules_therapist_id"),
        "availability_rules",
        ["therapist_id"],
        unique=False,
    )
    op.create_table(
        "therapist_services",
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["service_id"], ["services.id"], name=op.f("fk_therapist_services_service_id")
        ),
        sa.ForeignKeyConstraint(
            ["therapist_id"], ["therapists.id"], name=op.f("fk_therapist_services_therapist_id")
        ),
        sa.PrimaryKeyConstraint("therapist_id", "service_id", name=op.f("pk_therapist_services")),
    )
    op.create_index(
        op.f("ix_therapist_services_service_id"), "therapist_services", ["service_id"], unique=False
    )
    op.create_table(
        "appointment_status_history",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("appointment_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.Text(), nullable=True),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "from_status IN ('held', 'pending_payment', 'confirmed', 'checked_in', 'completed', 'cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired')",
            name=op.f("ck_appointment_status_history_from_status"),
        ),
        sa.CheckConstraint(
            "to_status IN ('held', 'pending_payment', 'confirmed', 'checked_in', 'completed', 'cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired')",
            name=op.f("ck_appointment_status_history_to_status"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_appointment_status_history_actor_id")
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"],
            ["appointments.id"],
            name=op.f("fk_appointment_status_history_appointment_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_appointment_status_history")),
    )
    op.create_index(
        op.f("ix_appointment_status_history_appointment_id"),
        "appointment_status_history",
        ["appointment_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_appointment_status_history_appointment_id"),
        table_name="appointment_status_history",
    )
    op.drop_table("appointment_status_history")
    op.drop_index(op.f("ix_therapist_services_service_id"), table_name="therapist_services")
    op.drop_table("therapist_services")
    op.drop_index(op.f("ix_availability_rules_therapist_id"), table_name="availability_rules")
    op.drop_table("availability_rules")
    op.drop_index(
        op.f("ix_availability_exceptions_therapist_id"), table_name="availability_exceptions"
    )
    op.drop_table("availability_exceptions")
    op.drop_index(op.f("ix_appointments_therapist_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_patient_id"), table_name="appointments")
    op.drop_table("appointments")
    op.drop_table("services")
    op.drop_table("rooms")
