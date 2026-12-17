"""Machine à états des rendez-vous, gardée par PostgreSQL (B-BKG-05).

Un déclencheur refuse toute transition absente de la liste et écrit lui-même la ligne
d'historique : aucun changement d'état ne peut échapper au journal. L'auteur vient du
réglage de transaction « clinique.actor_id » ; vide, c'est le système.

La liste est recopiée ici, figée : une migration ne dépend pas du code de l'API. Un
test vérifie qu'elle reste identique à app/services/appointment_status.py.
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

INITIAL = ("held", "confirmed")
TRANSITIONS = (
    ("held", "pending_payment"),
    ("held", "expired"),
    ("held", "cancelled_by_patient"),
    ("pending_payment", "confirmed"),
    ("pending_payment", "expired"),
    ("pending_payment", "cancelled_by_patient"),
    ("pending_payment", "cancelled_by_clinic"),
    ("confirmed", "checked_in"),
    ("confirmed", "cancelled_by_patient"),
    ("confirmed", "cancelled_by_clinic"),
    ("confirmed", "no_show"),
    ("checked_in", "completed"),
)


def sql_values(pairs: tuple[tuple[str, str], ...]) -> str:
    return ", ".join(f"('{before}', '{after}')" for before, after in pairs)


def upgrade() -> None:
    initial = ", ".join(f"'{status}'" for status in INITIAL)
    op.execute(f"""
        CREATE FUNCTION follow_appointment_status() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.status NOT IN ({initial}) THEN
                    RAISE EXCEPTION 'rendez-vous créé dans l''état %', NEW.status
                        USING ERRCODE = 'check_violation',
                              CONSTRAINT = 'appointment_transition';
                END IF;
            ELSIF NEW.status IS NOT DISTINCT FROM OLD.status THEN
                RETURN NULL;
            ELSIF (OLD.status, NEW.status) NOT IN (VALUES {sql_values(TRANSITIONS)}) THEN
                RAISE EXCEPTION 'transition interdite : % -> %', OLD.status, NEW.status
                    USING ERRCODE = 'check_violation', CONSTRAINT = 'appointment_transition';
            END IF;
            -- clock_timestamp : l'heure réelle, pour ordonner deux changements d'une transaction.
            INSERT INTO appointment_status_history
                (appointment_id, from_status, to_status, actor_id, created_at)
            VALUES (
                NEW.id,
                CASE WHEN TG_OP = 'UPDATE' THEN OLD.status END,
                NEW.status,
                NULLIF(current_setting('clinique.actor_id', true), '')::uuid,
                clock_timestamp()
            );
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER appointments_follow_status
        AFTER INSERT OR UPDATE OF status ON appointments
        FOR EACH ROW EXECUTE FUNCTION follow_appointment_status()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER appointments_follow_status ON appointments")
    op.execute("DROP FUNCTION follow_appointment_status()")
