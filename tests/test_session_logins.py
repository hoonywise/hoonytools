"""Tests for reading, saving and forgetting a login in libs/session.py."""

import pytest
from keyring.errors import KeyringLocked
from logins import ENTRY, MARKED, PLAIN

from libs import session


def test_save_puts_the_password_in_the_store_only(store, config):
    config.write("[theme]\npreset = nord\n")

    assert session.save_login("schema1", "SCOTT", "secret", "MYDB") is None

    assert store.entries == {ENTRY: "secret"}
    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB", "password_saved": "credential store"}
    assert config.section("theme") == {"preset": "nord"}


def test_save_creates_the_file_and_its_folder(config):
    config.path.parent.rmdir()

    assert session.save_login("schema1", "SCOTT", "secret", "MYDB") is None

    assert config.section("schema1")["user"] == "SCOTT"


def test_save_replaces_a_password_in_the_file(store, config):
    config.write(PLAIN)

    assert session.save_login("schema1", "SCOTT", "new", "MYDB") is None

    assert store.entries == {ENTRY: "new"}
    assert "password" not in config.section("schema1")


def test_read_gets_the_password_from_the_store(store, config):
    config.write(MARKED)
    store.entries[ENTRY] = "secret"

    assert session.read_login("schema1") == session.SavedLogin("SCOTT", "MYDB", "secret", True, None)


def test_read_without_marker_does_not_ask_the_store(store, config):
    config.write(PLAIN)

    assert session.read_login("schema1") == session.SavedLogin("SCOTT", "MYDB", "secret", False, None)
    assert session.read_login("schema2") is None
    assert store.calls == 0


def test_read_reports_a_missing_entry(config):
    config.write(MARKED)

    login = session.read_login("schema1")

    assert login is not None
    assert (login.password, login.in_store) == ("", True)
    assert login.problem


def test_read_reports_an_unreadable_store(store, config):
    config.write(MARKED)
    store.error = KeyringLocked()

    login = session.read_login("schema1")

    assert login is not None
    assert (login.password, login.in_store) == ("", True)
    assert login.problem
    assert "KeyringLocked" in login.problem


def test_changing_the_login_removes_the_old_entry(store, config):
    config.write(MARKED)
    store.entries[ENTRY] = "old"

    session.save_login("schema1", "ADAMS", "new", "MYDB")

    assert store.entries == {("HoonyTools", "ADAMS@MYDB"): "new"}


@pytest.mark.parametrize(
    "action",
    [
        lambda: session.save_login("schema1", "ADAMS", "new", "MYDB"),
        lambda: session.forget_login("schema1"),
    ],
    ids=["change", "forget"],
)
def test_an_entry_used_by_the_other_schema_stays(store, config, action):
    config.write(MARKED + MARKED.replace("schema1", "schema2"))
    store.entries[ENTRY] = "secret"

    action()

    assert store.entries[ENTRY] == "secret"


def test_failed_save_keeps_no_password_in_the_file(store, config):
    config.write(MARKED)
    store.error = KeyringLocked()

    problem = session.save_login("schema1", "SCOTT", "secret", "MYDB")

    assert problem
    assert "KeyringLocked" in problem
    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB"}


def test_failed_save_drops_an_outdated_password_from_the_file(store, config):
    config.write(PLAIN)
    store.error = KeyringLocked()

    assert session.save_login("schema1", "SCOTT", "new", "MYDB")

    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB"}


def test_failed_save_of_the_login_already_in_the_file_changes_nothing(store, config):
    config.write(PLAIN)
    store.error = KeyringLocked()

    assert session.save_login("schema1", "SCOTT", "secret", "MYDB") is None

    assert config.text() == PLAIN


def test_forget_removes_section_and_entry(store, config):
    config.write(MARKED)
    store.entries[ENTRY] = "secret"

    assert session.forget_login("schema1") is None

    assert store.entries == {}
    assert session.read_login("schema1") is None


def test_forget_without_a_saved_login_does_not_ask_the_store(store, config):
    config.write("[theme]\npreset = nord\n")

    assert session.forget_login("schema1") is None

    assert store.calls == 0


def test_forget_removes_the_section_even_if_the_store_fails(store, config):
    config.write(MARKED)
    store.error = KeyringLocked()

    problem = session.forget_login("schema1")

    assert problem
    assert "KeyringLocked" in problem
    store.error = None
    assert session.read_login("schema1") is None


def test_a_file_that_cannot_be_parsed_is_not_overwritten(config):
    config.write("not an ini file\n")

    assert session.read_login("schema1") is None
    assert session.save_login("schema1", "SCOTT", "secret", "MYDB")
    assert session.forget_login("schema1")

    assert config.text() == "not an ini file\n"


def test_a_file_that_cannot_be_written_is_a_problem(config, monkeypatch):
    def fail(cfg):
        raise PermissionError

    config.write(MARKED)
    monkeypatch.setattr(session, "_write_config", fail)

    assert session.save_login("schema1", "SCOTT", "new", "MYDB")
    assert session.forget_login("schema1")
