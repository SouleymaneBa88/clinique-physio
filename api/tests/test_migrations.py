from alembic import command
from sqlalchemy import inspect

from app.core.database import get_engine


def test_models_match_migrations(alembic_config):
    # Échoue si un modèle a changé sans nouvelle migration.
    command.check(alembic_config)


def test_migrations_can_be_undone(alembic_config):
    command.downgrade(alembic_config, "base")
    assert set(inspect(get_engine()).get_table_names()) <= {"alembic_version"}

    command.upgrade(alembic_config, "head")
    assert "users" in inspect(get_engine()).get_table_names()
