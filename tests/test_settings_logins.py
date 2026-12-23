"""Tests for what Settings does with the logins on the Connections tab."""

import pytest
from keyring.errors import KeyringLocked
from logins import CREDS, ENTRY, MARKED, PLAIN

from libs import session, settings
from libs.session import SavedLogin
from libs.settings import apply_login, login_change, login_errors

READ = SavedLogin("SCOTT", "MYDB", "secret", True, None)
UNREAD = SavedLogin("SCOTT", "MYDB", "", True, "locked")
NO_PASSWORD = SavedLogin("SCOTT", "MYDB", "", False, None)
IN_FILE = SavedLogin("SCOTT", "MYDB", "secret", False, None)


@pytest.mark.parametrize(
    ("loaded", "fields", "expected"),
    [
        (None, ("", "", ""), "keep"),
        (None, ("SCOTT", "secret", "MYDB"), "save"),
        (None, ("SCOTT", "", "MYDB"), "incomplete"),
        (READ, ("SCOTT", "secret", "MYDB"), "keep"),
        (READ, ("SCOTT", "new", "MYDB"), "save"),
        (READ, ("SCOTT", "", "MYDB"), "incomplete"),
        (READ, ("", "", ""), "forget"),
        (UNREAD, ("SCOTT", "", "MYDB"), "keep"),
        (UNREAD, ("ADAMS", "", "MYDB"), "incomplete"),
        (UNREAD, ("SCOTT", "new", "MYDB"), "save"),
        (UNREAD, ("", "", ""), "forget"),
        (NO_PASSWORD, ("SCOTT", "", "MYDB"), "keep"),
        (NO_PASSWORD, ("SCOTT", "secret", "MYDB"), "save"),
        (IN_FILE, ("SCOTT", "secret", "MYDB"), "save"),
    ],
)
def test_login_change(loaded, fields, expected):
    assert login_change(loaded, *fields) == expected


def test_a_changed_login_is_saved_and_used(store):
    assert apply_login("schema1", None, "SCOTT", "secret", "MYDB") == (True, None)

    assert store.entries == {ENTRY: "secret"}
    assert session.get_credentials("schema1") == CREDS


def test_a_login_that_cannot_be_saved_is_used_all_the_same(store):
    store.error = KeyringLocked()

    is_new, problem = apply_login("schema1", None, "SCOTT", "secret", "MYDB")

    assert is_new
    assert problem
    assert "KeyringLocked" in problem
    assert session.get_credentials("schema1") == CREDS


def test_cleared_fields_remove_the_login(store, config):
    config.write(MARKED)
    store.entries[ENTRY] = "secret"
    session.load_saved_credentials()

    assert apply_login("schema1", READ, "", "", "") == (False, None)

    assert store.entries == {}
    assert session.read_login("schema1") is None
    assert session.get_credentials("schema1") is None


def test_unchanged_fields_write_nothing(store, config):
    config.write(MARKED)
    session.set_credentials("schema1", dict(CREDS))

    assert apply_login("schema1", READ, "SCOTT", "secret", "MYDB") == (False, None)

    assert config.text() == MARKED
    assert store.calls == 0


def test_a_password_that_became_readable_is_used_after_ok():
    """The store was locked at the start, and unlocked before Settings was opened."""
    assert apply_login("schema1", READ, "SCOTT", "secret", "MYDB") == (True, None)

    assert session.get_credentials("schema1") == CREDS


def test_ok_with_empty_fields_drops_a_mistyped_login_that_was_not_saved():
    """Otherwise every tool would go on using it until the app is closed."""
    session.set_credentials("schema1", {**CREDS, "password": "mistyped", "save": False})

    assert apply_login("schema1", None, "", "", "") == (False, None)

    assert session.get_credentials("schema1") is None


def test_ok_with_an_unreadable_password_keeps_the_login_in_use():
    session.set_credentials("schema1", dict(CREDS))

    assert apply_login("schema1", UNREAD, "SCOTT", "", "MYDB") == (False, None)

    assert session.get_credentials("schema1") == CREDS


def test_no_errors_for_complete_empty_and_unread_logins():
    assert login_errors([("Schema 1", READ, ("SCOTT", "secret", "MYDB")), ("Schema 2", None, ("", "", ""))]) == []
    assert login_errors([("Schema 1", READ, ("SCOTT", "secret", "MYDB")), ("Schema 2", UNREAD, ("SCOTT", "", "MYDB"))]) == []


def test_an_incomplete_login_is_an_error():
    assert login_errors([("Schema 1", None, ("SCOTT", "", "")), ("Schema 2", None, ("", "", ""))]) == [
        "Schema 1: All fields (Username, Password, DSN) are required."
    ]


def test_two_passwords_for_one_login_are_an_error():
    """One login has one password. Saving both would keep the last one only."""
    errors = login_errors([("Schema 1", READ, ("SCOTT", "new", "MYDB")), ("Schema 2", READ, ("scott", "secret", "mydb"))])

    assert errors == ["Schema 1 and Schema 2 have the same login, but different passwords."]


def test_ok_moves_a_password_that_is_still_in_the_file(store, config):
    config.write(PLAIN)
    store.entries[ENTRY] = "outdated"

    apply_login("schema1", IN_FILE, "SCOTT", "secret", "MYDB")

    assert store.entries == {ENTRY: "secret"}
    assert "secret" not in config.text()


def test_settings_reads_the_file_in_any_encoding(config, monkeypatch):
    monkeypatch.setattr("locale.getencoding", lambda: "cp1252")
    config.path.write_bytes(MARKED.replace("SCOTT", "J\u00c4GER").encode("cp1252"))

    assert settings._load_config().get("schema1", "user") == "J\u00c4GER"
