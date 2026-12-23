"""Tests for what the login window in libs/oracle_db_connector.py saves."""

import pytest
from keyring.errors import KeyringLocked
from logins import CREDS, ENTRY, MARKED

from libs import oracle_db_connector, session


@pytest.fixture
def shown(monkeypatch):
    """The message boxes a test would have opened."""
    boxes = []
    monkeypatch.setattr(oracle_db_connector, "_safe_messagebox", lambda *args, **kwargs: boxes.append(args))
    return boxes


def test_ticked_saves_the_login(store, config, shown):
    oracle_db_connector._remember_login("schema1", CREDS, None)

    assert store.entries == {ENTRY: "secret"}
    assert "password" not in config.section("schema1")
    assert shown == []


def test_unticked_forgets_the_saved_login(store, config, shown):
    config.write(MARKED)
    store.entries[ENTRY] = "secret"

    oracle_db_connector._remember_login("schema1", {**CREDS, "save": False}, None)

    assert store.entries == {}
    assert session.read_login("schema1") is None
    assert shown == []


def test_a_failed_save_is_shown(store, shown):
    store.error = KeyringLocked()

    oracle_db_connector._remember_login("schema1", CREDS, None)

    assert len(shown) == 1
    assert shown[0][:2] == ("showwarning", "Password not saved")
    assert "KeyringLocked" in shown[0][2]
    assert "secret" not in shown[0][2]


def test_a_failed_removal_is_logged(store, config, shown, caplog):
    config.write(MARKED)
    store.error = KeyringLocked()

    oracle_db_connector._remember_login("schema1", {**CREDS, "save": False}, None)

    assert "KeyringLocked" in caplog.text
    assert shown == []


def test_a_new_login_is_used_and_not_saved_a_second_time(store, config, monkeypatch):
    monkeypatch.setattr(oracle_db_connector, "_prompt_for_credentials", lambda schema, root: dict(CREDS))
    monkeypatch.setattr(oracle_db_connector.oracledb, "init_oracle_client", lambda: None)
    monkeypatch.setattr(oracle_db_connector.oracledb, "connect", lambda **kwargs: kwargs)

    connection = oracle_db_connector.get_db_connection("schema1")

    assert connection is not None
    assert connection["password"] == "secret"
    assert session.get_credentials("schema1") == CREDS
    assert store.calls == 0
    assert not config.path.exists()
