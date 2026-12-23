"""Tests for libs/password_store.py."""

import sys

import pytest
from keyring.errors import KeyringLocked, NoKeyringError, PasswordDeleteError

from libs import password_store


def test_entry_name_ignores_case_and_spaces():
    assert password_store.entry_name(" scott ", "mydb") == "SCOTT@MYDB"


def test_saved_password_is_read_back(store):
    password_store.set_password("scott", "mydb", "p%ss wörd")

    assert store.entries == {("HoonyTools", "SCOTT@MYDB"): "p%ss wörd"}
    assert password_store.get_password("SCOTT", "MYDB") == "p%ss wörd"


def test_delete_removes_the_entry(store):
    store.entries[("HoonyTools", "SCOTT@MYDB")] = "secret"

    password_store.delete_password("scott", "mydb")

    assert store.entries == {}


def test_a_refused_delete_is_a_store_error(store, monkeypatch):
    def refuse(service, username):
        raise PasswordDeleteError("secret")

    store.entries[("HoonyTools", "SCOTT@MYDB")] = "secret"
    monkeypatch.setattr(store, "delete_password", refuse)

    with pytest.raises(password_store.StoreError, match="PasswordDeleteError"):
        password_store.delete_password("scott", "mydb")


def test_missing_entry_is_none_and_can_be_deleted():
    assert password_store.get_password("scott", "mydb") is None
    password_store.delete_password("scott", "mydb")


def test_set_fails_when_the_store_returns_something_else(store, monkeypatch):
    monkeypatch.setattr(store, "get_password", lambda service, username: "other")

    with pytest.raises(password_store.StoreError):
        password_store.set_password("scott", "mydb", "secret")


@pytest.mark.parametrize(
    "error", [KeyringLocked("secret"), NoKeyringError("secret"), OSError("secret"), ValueError("secret")]
)
@pytest.mark.parametrize(
    "call",
    [
        lambda: password_store.get_password("scott", "mydb"),
        lambda: password_store.set_password("scott", "mydb", "secret"),
        lambda: password_store.delete_password("scott", "mydb"),
    ],
    ids=["get", "set", "delete"],
)
def test_every_failure_is_a_store_error_without_details(store, error, call):
    store.error = error

    with pytest.raises(password_store.StoreError) as caught:
        call()

    assert type(error).__name__ in str(caught.value)
    assert "secret" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_without_keyring_installed(monkeypatch):
    monkeypatch.setitem(sys.modules, "keyring", None)

    with pytest.raises(password_store.StoreError, match="keyring package is not installed"):
        password_store.get_password("scott", "mydb")
