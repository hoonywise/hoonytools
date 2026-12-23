"""Tests for what Settings does with the logins on the Connections tab."""

import pytest
from keyring.errors import KeyringLocked
from logins import CREDS, ENTRY, MARKED

from libs import session
from libs.session import SavedLogin
from libs.settings import apply_login, login_change

READ = SavedLogin("SCOTT", "MYDB", "secret", True, None)
UNREAD = SavedLogin("SCOTT", "MYDB", "", True, "locked")
NO_PASSWORD = SavedLogin("SCOTT", "MYDB", "", False, None)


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
