"""Crée un rôle aux droits limités pour l'API.

Le rôle clinique_api ne peut pas se connecter lui-même : un compte avec mot de passe,
créé à la main, en devient membre. Aucun secret ne passe ainsi par une migration.

Chaque nouvelle table devra accorder ses droits dans sa propre migration.
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# Lecture et ajout seulement : ces tables servent de preuve.
APPEND_ONLY = "audit_logs, appointment_status_history"
EDITABLE = """
    users, patients, therapists, care_assignments, consents,
    services, rooms, appointments
"""
# Lignes sans valeur de preuve, que l'API peut retirer.
REMOVABLE = """
    auth_sessions, refresh_tokens, email_tokens,
    therapist_services, availability_rules, availability_exceptions
"""


def upgrade() -> None:
    # Un rôle est commun à toutes les bases du serveur : il peut déjà exister.
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinique_api') THEN
                CREATE ROLE clinique_api NOLOGIN;
            END IF;
        END
        $$
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO clinique_api")
    op.execute(f"GRANT SELECT, INSERT ON {APPEND_ONLY} TO clinique_api")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {EDITABLE} TO clinique_api")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {REMOVABLE} TO clinique_api")


def downgrade() -> None:
    # Le rôle reste, car une autre base du serveur peut l'utiliser.
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM clinique_api")
    op.execute("REVOKE USAGE ON SCHEMA public FROM clinique_api")
