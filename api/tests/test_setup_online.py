import stat

import pytest
from sqlalchemy import create_engine, make_url, text

from scripts import setup_online
from scripts.setup_online import SetupError, check_account, create_account, write_urls
from tests.conftest import TEST_DATABASE_URL

ACCOUNT = "clinique_app_test"
OWNER = make_url(TEST_DATABASE_URL)


@pytest.fixture
def account():
    """Un compte est commun à tout le serveur : il faut le retirer après le test."""
    yield ACCOUNT
    engine = create_engine(OWNER, isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text(f"DROP ROLE IF EXISTS {ACCOUNT}"))
    engine.dispose()


def test_the_account_has_limited_rights(account):
    check_account(create_account(OWNER, account))


def test_running_again_changes_the_password(account):
    first = create_account(OWNER, account)
    second = create_account(OWNER, account)

    assert first.password != second.password
    check_account(second)


def test_a_powerful_account_is_refused():
    with pytest.raises(SetupError):
        check_account(OWNER)


def test_the_file_is_private(tmp_path):
    path = tmp_path / ".env.render"

    write_urls(OWNER, OWNER, path)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert path.read_text().splitlines()[1].startswith("MIGRATION_DATABASE_URL=postgresql")


@pytest.mark.parametrize(
    "answer",
    ["", "bonjour", "postgresql://serveur/base", "postgresql://clinique_app:secret@serveur/base"],
)
def test_a_wrong_url_is_refused_without_showing_it(monkeypatch, answer):
    monkeypatch.setattr(setup_online, "getpass", lambda prompt: answer)

    with pytest.raises(SetupError) as error:
        setup_online.read_owner_url()

    assert "secret" not in str(error.value)
