"""Crée les notes cliniques chiffrées, jamais supprimées (B-CLN-02, B-CLN-03, RA-B-07).

Deux déclencheurs gardent ces règles, même contre une requête SQL directe :
- toute suppression est refusée, pour tous les comptes ;
- une note signée ne change plus. Seule exception : le rechiffrement par le script de
  rotation de clé, qui l'annonce avec le réglage de transaction « clinique.key_rotation ».
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clinical_notes",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("appointment_id", sa.Uuid(), nullable=False),
        sa.Column("therapist_id", sa.Uuid(), nullable=False),
        sa.Column("content_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("amends_note_id", sa.Uuid(), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(version = 1) = (amends_note_id IS NULL)",
            name=op.f("ck_clinical_notes_amends_note_id"),
        ),
        sa.CheckConstraint("version >= 1", name=op.f("ck_clinical_notes_version")),
        sa.ForeignKeyConstraint(
            ["amends_note_id", "appointment_id"],
            ["clinical_notes.id", "clinical_notes.appointment_id"],
            name="fk_clinical_notes_amends_same_appointment",
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"], ["appointments.id"], name=op.f("fk_clinical_notes_appointment_id")
        ),
        sa.ForeignKeyConstraint(
            ["therapist_id"], ["therapists.id"], name=op.f("fk_clinical_notes_therapist_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinical_notes")),
        sa.UniqueConstraint(
            "appointment_id", "version", name=op.f("uq_clinical_notes_appointment_id_version")
        ),
        sa.UniqueConstraint(
            "id", "appointment_id", name=op.f("uq_clinical_notes_id_appointment_id")
        ),
    )
    op.create_index(
        op.f("ix_clinical_notes_therapist_id"), "clinical_notes", ["therapist_id"], unique=False
    )

    op.execute("""
        CREATE FUNCTION refuse_note_deletion() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'une note clinique n''est jamais supprimée'
                USING ERRCODE = 'insufficient_privilege';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER clinical_notes_never_deleted
        BEFORE DELETE OR TRUNCATE ON clinical_notes
        FOR EACH STATEMENT EXECUTE FUNCTION refuse_note_deletion()
    """)
    op.execute("""
        CREATE FUNCTION protect_clinical_note() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.id, NEW.appointment_id, NEW.therapist_id, NEW.version,
                NEW.amends_note_id, NEW.created_at)
               IS DISTINCT FROM
               (OLD.id, OLD.appointment_id, OLD.therapist_id, OLD.version,
                OLD.amends_note_id, OLD.created_at) THEN
                RAISE EXCEPTION 'l''identité d''une note clinique ne change pas'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF OLD.signed_at IS NOT NULL THEN
                IF NEW.signed_at IS DISTINCT FROM OLD.signed_at THEN
                    RAISE EXCEPTION 'une note signée ne change plus'
                        USING ERRCODE = 'insufficient_privilege';
                END IF;
                IF NEW.content_encrypted IS DISTINCT FROM OLD.content_encrypted
                   AND current_setting('clinique.key_rotation', true) IS DISTINCT FROM 'on' THEN
                    RAISE EXCEPTION 'une note signée ne change plus : ajouter un addenda'
                        USING ERRCODE = 'insufficient_privilege';
                END IF;
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER clinical_notes_signed_are_final
        BEFORE UPDATE ON clinical_notes
        FOR EACH ROW EXECUTE FUNCTION protect_clinical_note()
    """)
    # Lecture, ajout et brouillon modifiable ; aucun droit de suppression.
    op.execute("GRANT SELECT, INSERT, UPDATE ON clinical_notes TO clinique_api")


def downgrade() -> None:
    op.execute("REVOKE ALL ON clinical_notes FROM clinique_api")
    op.drop_index(op.f("ix_clinical_notes_therapist_id"), table_name="clinical_notes")
    op.drop_table("clinical_notes")
    op.execute("DROP FUNCTION protect_clinical_note()")
    op.execute("DROP FUNCTION refuse_note_deletion()")
