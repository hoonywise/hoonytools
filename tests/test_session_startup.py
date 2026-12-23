"""Tests for loading saved logins at startup, and for moving old passwords."""

import pytest
from keyring.errors import KeyringLocked
from logins import ENTRY, MARKED, PLAIN

from libs import gui_utils, session


def raise_permission_error(cfg):
    raise PermissionError


def loaded_password(schema="schema1"):
    credentials = session.get_credentials(schema)
    return credentials and credentials["password"]


def test_a_saved_login_is_loaded_without_a_line(store, config):
    config.write(MARKED)
    store.entries[ENTRY] = "secret"

    assert session.load_saved_credentials() == []

    assert session.get_credentials("schema1") == {"user": "SCOTT", "password": "secret", "dsn": "MYDB", "save": True}
    assert session.get_label("schema1") == "SCOTT"
    assert session.get_credentials("schema2") is None


def test_nothing_saved_does_not_ask_the_store(store):
    assert session.load_saved_credentials() == []
    assert store.calls == 0


def test_a_password_in_the_file_is_moved(store, config):
    config.write("[theme]\npreset = nord\n" + PLAIN)

    notices = session.load_saved_credentials()

    assert store.entries == {ENTRY: "secret"}
    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB", "password_saved": "credential store"}
    assert config.section("theme") == {"preset": "nord"}
    assert loaded_password() == "secret"
    assert len(notices) == 1
    assert "Schema 1" in notices[0]
    assert "secret" not in notices[0]
    assert session.load_saved_credentials() == []


def test_both_passwords_are_moved(store, config):
    config.write(PLAIN + PLAIN.replace("schema1", "schema2").replace("SCOTT", "ADAMS").replace("secret", "other"))

    assert len(session.load_saved_credentials()) == 2

    assert store.entries == {ENTRY: "secret", ("HoonyTools", "ADAMS@MYDB"): "other"}
    assert "password" not in config.section("schema1")
    assert "password" not in config.section("schema2")


def test_if_the_move_fails_the_file_stays_and_the_login_works(store, config):
    config.write(PLAIN)
    store.error = KeyringLocked()

    notices = session.load_saved_credentials()

    assert config.text() == PLAIN
    assert loaded_password() == "secret"
    assert len(notices) == 1
    assert "KeyringLocked" in notices[0]


def test_a_file_that_cannot_be_written_stays_and_the_login_works(store, config, monkeypatch):
    config.write(PLAIN)
    monkeypatch.setattr(session, "_write_config", raise_permission_error)

    notices = session.load_saved_credentials()

    assert config.text() == PLAIN
    assert loaded_password() == "secret"
    assert len(notices) == 1
    assert "PermissionError" in notices[0]
    assert store.entries == {}


def test_an_unreadable_password_leaves_the_schema_disconnected(store, config):
    config.write(MARKED)
    store.error = KeyringLocked()

    notices = session.load_saved_credentials()

    assert session.get_credentials("schema1") is None
    assert session.get_label("schema1") == "Not Connected"
    assert len(notices) == 1
    assert "KeyringLocked" in notices[0]


def test_a_password_typed_next_to_the_marker_wins(store, config):
    config.write(MARKED + "password = new\n")
    store.entries[ENTRY] = "old"

    session.load_saved_credentials()

    assert loaded_password() == "new"
    assert store.entries == {ENTRY: "new"}
    assert "password" not in config.section("schema1")


@pytest.mark.parametrize(("typed", "meant"), [("p%ss", "p%ss"), ("p%%ss", "p%ss"), ("p%(x)s", "p%(x)s")])
def test_a_percent_sign_in_a_typed_password(store, config, typed, meant):
    config.write(PLAIN.replace("secret", typed))

    session.load_saved_credentials()

    assert loaded_password() == meant
    assert store.entries == {ENTRY: meant}


@pytest.mark.parametrize("missing", ["user = SCOTT\n", "dsn = MYDB\n"])
def test_an_incomplete_login_is_left_alone(store, config, missing):
    text = PLAIN.replace(missing, "")
    config.write(text)

    session.load_saved_credentials()

    assert config.text() == text
    assert store.calls == 0
    assert session.get_credentials("schema1") is None
    assert session.read_login("schema1") is not None


def test_a_file_that_cannot_be_parsed_does_not_stop_the_start(config):
    config.write("not an ini file\n")

    notices = session.load_saved_credentials()

    assert len(notices) == 1
    assert "config.ini" in notices[0]
    assert config.text() == "not an ini file\n"


def test_a_broken_file_does_not_put_its_lines_in_the_log(config, caplog):
    caplog.set_level("DEBUG")
    config.write("password = secret\n")

    notices = session.load_saved_credentials()
    session.read_login("schema1")
    problems = [session.save_login("schema1", "SCOTT", "new", "MYDB"), session.forget_login("schema1")]

    assert "secret" not in caplog.text
    assert "secret" not in str(notices + problems)


def test_different_passwords_for_one_login_are_not_moved(store, config):
    text = PLAIN + PLAIN.replace("schema1", "schema2").replace("secret", "outdated")
    config.write(text)

    notices = session.load_saved_credentials()

    assert config.text() == text
    assert store.entries == {}
    assert (loaded_password("schema1"), loaded_password("schema2")) == ("secret", "outdated")
    assert len(notices) == 2
    assert all("different password" in notice for notice in notices)


def test_a_typed_password_does_not_replace_the_one_the_other_schema_uses(store, config):
    text = MARKED + PLAIN.replace("schema1", "schema2").replace("secret", "outdated")
    config.write(text)
    store.entries[ENTRY] = "secret"

    notices = session.load_saved_credentials()

    assert config.text() == text
    assert store.entries == {ENTRY: "secret"}
    assert (loaded_password("schema1"), loaded_password("schema2")) == ("secret", "outdated")
    assert len(notices) == 1


def test_the_same_password_in_both_schemas_is_moved(store, config):
    config.write(PLAIN + PLAIN.replace("schema1", "schema2"))

    session.load_saved_credentials()

    assert store.entries == {ENTRY: "secret"}
    assert "secret" not in config.text()


def test_the_theme_code_does_not_put_lines_of_a_broken_file_in_the_log(config, monkeypatch, caplog):
    caplog.set_level("DEBUG")
    monkeypatch.setattr(gui_utils, "_get_config_path", lambda: str(config.path))
    config.write("password = secret\n")

    gui_utils.load_theme_from_config()
    gui_utils.load_custom_colors_from_config()
    gui_utils.load_picker_custom_colors()
    session.clear_unsaved_credentials()

    assert "secret" not in caplog.text


def test_a_newer_password_in_the_store_is_not_overwritten(store, config):
    """Another copy of the app saved it, and this config.ini is an old one."""
    config.write(PLAIN.replace("secret", "outdated"))
    store.entries[ENTRY] = "secret"

    notices = session.load_saved_credentials()

    assert store.entries == {ENTRY: "secret"}
    assert "outdated" in config.text()
    assert loaded_password() == "outdated"
    assert len(notices) == 1
    assert "different" in notices[0]
    assert "outdated" not in notices[0]


def test_a_store_that_fails_only_once_does_not_hide_a_different_password(store, config, monkeypatch):
    real_get = store.get_password
    answers = iter([KeyringLocked()])

    def get(service, username):
        error = next(answers, None)
        if error:
            raise error
        return real_get(service, username)

    config.write(MARKED + PLAIN.replace("schema1", "schema2").replace("secret", "outdated"))
    store.entries[ENTRY] = "secret"
    monkeypatch.setattr(store, "get_password", get)

    session.load_saved_credentials()

    assert store.entries == {ENTRY: "secret"}
