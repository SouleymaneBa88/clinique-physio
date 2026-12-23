"""Documents de l'assistant téléversés par l'administration (B-ADM-06)."""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "kb_documents",
        sa.Column("origin", sa.Text(), server_default=sa.text("'repository'"), nullable=False),
    )
    op.add_column("kb_documents", sa.Column("body", sa.Text(), nullable=True))
    op.add_column("kb_documents", sa.Column("filename", sa.Text(), nullable=True))
    op.add_column("kb_documents", sa.Column("uploaded_by", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_kb_documents_uploaded_by"),
        "kb_documents",
        "users",
        ["uploaded_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        op.f("ck_kb_documents_origin"), "kb_documents", "origin IN ('repository', 'admin')"
    )
    op.create_check_constraint(
        op.f("ck_kb_documents_admin_body"),
        "kb_documents",
        "origin = 'repository' OR body IS NOT NULL",
    )


def downgrade() -> None:
    op.execute("DELETE FROM kb_documents WHERE origin = 'admin'")
    op.drop_constraint(op.f("ck_kb_documents_admin_body"), "kb_documents", type_="check")
    op.drop_constraint(op.f("ck_kb_documents_origin"), "kb_documents", type_="check")
    op.drop_constraint(op.f("fk_kb_documents_uploaded_by"), "kb_documents", type_="foreignkey")
    for column in ("uploaded_by", "filename", "body", "origin"):
        op.drop_column("kb_documents", column)
