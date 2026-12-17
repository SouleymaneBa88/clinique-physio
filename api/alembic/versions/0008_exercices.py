"""Crée la bibliothèque d'exercices, les programmes et les séances (B-EXE-01 à 03)."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exercises",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name_fr", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("description_fr", sa.Text(), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=False),
        sa.Column("instructions_fr", sa.Text(), nullable=False),
        sa.Column("instructions_en", sa.Text(), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("default_sets", sa.Integer(), nullable=False),
        sa.Column("default_reps", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint(
            "default_reps BETWEEN 1 AND 100", name=op.f("ck_exercises_default_reps")
        ),
        sa.CheckConstraint("default_sets BETWEEN 1 AND 10", name=op.f("ck_exercises_default_sets")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercises")),
    )
    op.create_table(
        "programs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("weeks", sa.Integer(), nullable=False),
        sa.Column("notes_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("weeks BETWEEN 1 AND 52", name=op.f("ck_programs_weeks")),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["patients.id"], name=op.f("fk_programs_patient_id")
        ),
        sa.ForeignKeyConstraint(
            ["therapist_id"], ["therapists.id"], name=op.f("fk_programs_therapist_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_programs")),
    )
    op.create_index(op.f("ix_programs_patient_id"), "programs", ["patient_id"], unique=False)
    op.create_index(op.f("ix_programs_therapist_id"), "programs", ["therapist_id"], unique=False)
    op.create_table(
        "program_items",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("program_id", sa.Uuid(), nullable=False),
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("sets", sa.Integer(), nullable=False),
        sa.Column("reps", sa.Integer(), nullable=False),
        sa.Column("frequency", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("frequency BETWEEN 1 AND 14", name=op.f("ck_program_items_frequency")),
        sa.CheckConstraint("position >= 0", name=op.f("ck_program_items_position")),
        sa.CheckConstraint("reps BETWEEN 1 AND 100", name=op.f("ck_program_items_reps")),
        sa.CheckConstraint("sets BETWEEN 1 AND 10", name=op.f("ck_program_items_sets")),
        sa.ForeignKeyConstraint(
            ["exercise_id"], ["exercises.id"], name=op.f("fk_program_items_exercise_id")
        ),
        sa.ForeignKeyConstraint(
            ["program_id"], ["programs.id"], name=op.f("fk_program_items_program_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_program_items")),
        sa.UniqueConstraint(
            "program_id", "position", name=op.f("uq_program_items_program_id_position")
        ),
    )
    op.create_index(
        op.f("ix_program_items_exercise_id"), "program_items", ["exercise_id"], unique=False
    )
    op.create_table(
        "exercise_logs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("program_item_id", sa.Uuid(), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pain_level", sa.SmallInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("pain_level BETWEEN 0 AND 10", name=op.f("ck_exercise_logs_pain_level")),
        sa.ForeignKeyConstraint(
            ["program_item_id"], ["program_items.id"], name=op.f("fk_exercise_logs_program_item_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercise_logs")),
    )
    op.create_index(
        op.f("ix_exercise_logs_program_item_id"), "exercise_logs", ["program_item_id"], unique=False
    )
    # Un exercice retiré se désactive ; une séance cochée par erreur peut être retirée.
    op.execute("GRANT SELECT, INSERT, UPDATE ON exercises, programs TO clinique_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON program_items TO clinique_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON exercise_logs TO clinique_api")


def downgrade() -> None:
    op.execute("REVOKE ALL ON exercises, programs, program_items, exercise_logs FROM clinique_api")
    op.drop_index(op.f("ix_exercise_logs_program_item_id"), table_name="exercise_logs")
    op.drop_table("exercise_logs")
    op.drop_index(op.f("ix_program_items_exercise_id"), table_name="program_items")
    op.drop_table("program_items")
    op.drop_index(op.f("ix_programs_therapist_id"), table_name="programs")
    op.drop_index(op.f("ix_programs_patient_id"), table_name="programs")
    op.drop_table("programs")
    op.drop_table("exercises")
