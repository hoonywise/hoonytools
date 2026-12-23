# Saved Passwords in the Credential Store: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** HoonyTools keeps saved Oracle passwords in the credential store of the operating system instead of `libs/config.ini`, with the same windows as today.

**Architecture:** `libs/password_store.py` is the only code that uses `keyring`. `libs/session.py` is the only code that reads or writes `[schema1]` and `[schema2]`. The login window and Settings call `session` and no longer touch the file for logins.

**Tech Stack:** Python 3.13, tkinter, configparser, keyring, pytest, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-12-22-saved-passwords-design.md`

## Global Constraints

- Service name `HoonyTools`; entry name `USER@DSN` in capitals.
- File marker: `password_saved = credential store`. A section with the marker has no `password` option.
- A new password is never written to `config.ini`.
- The app starts without `keyring` installed and with a store that fails in any way.
- The store is only asked when the file has the marker, or when a password is being saved, moved or removed.
- Messages and logs name the kind of error (`type(e).__name__`), never a password and never `str(e)` of a store error.
- Tests never touch the real store or the real `libs/config.ini`. Never open or print the real one.
- The repository is public: only made-up logins (`SCOTT`, `MYDB`) in code, tests and documents.
- Run tests with `.venv/bin/python -m pytest -q tests`. `ruff check` and `pyright --pythonpath .venv/bin/python` must be green on new files and add no finding to changed ones.

## Review Focus

1. A password with `%` typed into the file by hand: it loads and moves unchanged; `%%` still means `%`, as today. (Task 3)
2. `config.ini` cannot be written during the move, as in a read-only shared folder: the login works and the file is unchanged. (Task 3)
3. `config.ini` cannot be parsed, for example half synced: the app starts, and saving a login does not overwrite the file. (Tasks 2 and 3)
4. A new password typed into the file while the marker is still there: the typed one wins and is moved. (Task 3)
5. A section with a password but no DSN or no username: no crash, nothing moved, and the login window opens with what is there. (Task 3)

---

### Task 1: The password store

**Files:**
- Create: `libs/password_store.py`, `tests/conftest.py`, `tests/test_password_store.py`
- Modify: `requirements.txt` (add `keyring`)

**Interfaces:**
- Produces, in `libs.password_store`:
  - `SERVICE = "HoonyTools"`
  - `class StoreError(Exception)`: its text is safe to show
  - `entry_name(user: str, dsn: str) -> str`
  - `get_password(user: str, dsn: str) -> str | None`: `None` when there is no entry
  - `set_password(user: str, dsn: str, password: str) -> None`: writes, reads back, compares
  - `delete_password(user: str, dsn: str) -> None`: a missing entry is not an error
- Produces, in `tests/conftest.py`: autouse fixture `store`, an in-memory `keyring.backend.KeyringBackend` set with `keyring.set_keyring` and restored afterwards. `store.entries: dict[tuple[str, str], str]`, `store.error: Exception | None` (raised by every call when set), `store.calls: int`.

- [ ] **Step 1: Install and set up.** Add `keyring` to `requirements.txt`, then `uv pip install --python .venv/bin/python -r requirements.txt`. Write `tests/conftest.py`; it also puts the repository root on `sys.path`.

- [ ] **Step 2: Write the failing tests**

```python
def test_entry_name_ignores_case_and_spaces():
    assert password_store.entry_name(" scott ", "mydb") == "SCOTT@MYDB"

def test_saved_password_is_read_back(store):
    password_store.set_password("scott", "mydb", "p%ss wörd")
    assert store.entries == {("HoonyTools", "SCOTT@MYDB"): "p%ss wörd"}
    assert password_store.get_password("SCOTT", "MYDB") == "p%ss wörd"

def test_missing_entry_is_none_and_can_be_deleted():
    assert password_store.get_password("scott", "mydb") is None
    password_store.delete_password("scott", "mydb")

def test_set_fails_when_the_store_returns_something_else(store, monkeypatch):
    monkeypatch.setattr(store, "get_password", lambda service, username: "other")
    with pytest.raises(password_store.StoreError):
        password_store.set_password("scott", "mydb", "secret")

@pytest.mark.parametrize("error", [KeyringLocked("secret"), NoKeyringError("secret"), OSError("secret"), ValueError("secret")])
@pytest.mark.parametrize("call", [
    lambda: password_store.get_password("scott", "mydb"),
    lambda: password_store.set_password("scott", "mydb", "secret"),
    lambda: password_store.delete_password("scott", "mydb"),
])
def test_every_failure_is_a_store_error_without_details(store, error, call):
    store.error = error
    with pytest.raises(password_store.StoreError) as caught:
        call()
    assert type(error).__name__ in str(caught.value)
    assert "secret" not in str(caught.value)

def test_without_keyring_installed(monkeypatch):
    monkeypatch.setitem(sys.modules, "keyring", None)
    with pytest.raises(password_store.StoreError, match="keyring package is not installed"):
        password_store.get_password("scott", "mydb")
```

- [ ] **Step 3: Run them.** Expected: collection fails, no module `libs.password_store`.

- [ ] **Step 4: Implement the module.** Import `keyring` inside the functions. Catch `Exception`: on Windows raw `pywintypes.error` comes through. Raise `StoreError` with `from None`, so that a logged traceback cannot show the original text. `delete_password` reads first and returns when there is no entry, because `keyring` raises the same `PasswordDeleteError` for "missing" and "failed".

- [ ] **Step 5: Run the tests.** Expected: all pass. **Commit:** `Add the password store`

---

### Task 2: Reading, saving and forgetting a login

**Files:**
- Modify: `libs/session.py`
- Create: `tests/test_session_logins.py`, `tests/logins.py` (the constants `ENTRY`, `MARKED`, `PLAIN` and `CREDS` that the tests in Tasks 2 to 4 import); add fixture `config` to `tests/conftest.py`

**Interfaces:**
- Consumes: Task 1.
- Produces, in `libs.session`:
  - `CONFIG_PATH: Path`, used by every function in the module that opens the file
  - `_write_config(cfg: ConfigParser) -> None`: the only place in the module that writes it; raises `OSError`
  - `@dataclass(frozen=True) class SavedLogin: user: str; dsn: str; password: str; in_store: bool; problem: str | None`. `password` is `""` when there is none or it cannot be read; `problem` then says why.
  - `read_login(schema: str) -> SavedLogin | None`: `None` without a section. Never writes.
  - `save_login(schema: str, user: str, password: str, dsn: str) -> str | None`: `None` when saved, else the problem as a sentence for the user
  - `forget_login(schema: str) -> str | None`: the same
- Fixture `config` (autouse): points `session.CONFIG_PATH` at a file in `tmp_path` and resets `session.schemas` after each test; `config.write(text)`, `config.text()`, `config.section(name) -> dict[str, str]`.

**Rules for `save_login`:**
1. Store first, then the file: `user`, `dsn` and the marker; `password` is removed.
2. Then delete the entry of the schema's previous login, if it had the marker, has another entry name, and the other schema does not use it.
3. If the store fails and the file already holds exactly this login with its password, leave the file and return `None`.
4. If the store fails otherwise, write `user` and `dsn` only, without marker and `password`, so that an outdated password is not used at the next start. Return the problem.
5. If the file cannot be read or parsed, do not write it. If it cannot be written, return the problem.

`forget_login` removes the section, and the entry if the section had the marker and the other schema does not use it. The section goes even if the entry cannot be deleted; that is returned as the problem.

- [ ] **Step 1: Write the failing tests**

```python
MARKED = "[schema1]\nuser = SCOTT\ndsn = MYDB\npassword_saved = credential store\n"
ENTRY = ("HoonyTools", "SCOTT@MYDB")

def test_save_puts_the_password_in_the_store_only(store, config):
    config.write("[theme]\npreset = nord\n")
    assert session.save_login("schema1", "SCOTT", "secret", "MYDB") is None
    assert store.entries == {ENTRY: "secret"}
    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB", "password_saved": "credential store"}
    assert config.section("theme") == {"preset": "nord"}

def test_read_gets_the_password_from_the_store(store, config):
    config.write(MARKED); store.entries[ENTRY] = "secret"
    assert session.read_login("schema1") == session.SavedLogin("SCOTT", "MYDB", "secret", True, None)

def test_read_without_marker_does_not_ask_the_store(store, config):
    config.write("[schema1]\nuser = SCOTT\ndsn = MYDB\npassword = secret\n")
    assert session.read_login("schema1") == session.SavedLogin("SCOTT", "MYDB", "secret", False, None)
    assert session.read_login("schema2") is None
    assert store.calls == 0

def test_read_reports_an_unreadable_store_and_a_missing_entry(store, config):
    config.write(MARKED)
    assert session.read_login("schema1").problem
    store.error = KeyringLocked()
    login = session.read_login("schema1")
    assert (login.password, login.in_store) == ("", True)
    assert "KeyringLocked" in login.problem

def test_changing_the_login_removes_the_old_entry(store, config):
    config.write(MARKED); store.entries[ENTRY] = "old"
    session.save_login("schema1", "ADAMS", "new", "MYDB")
    assert store.entries == {("HoonyTools", "ADAMS@MYDB"): "new"}

@pytest.mark.parametrize("action", [
    lambda: session.save_login("schema1", "ADAMS", "new", "MYDB"),
    lambda: session.forget_login("schema1"),
])
def test_an_entry_used_by_the_other_schema_stays(store, config, action):
    config.write(MARKED + MARKED.replace("schema1", "schema2")); store.entries[ENTRY] = "secret"
    action()
    assert store.entries[ENTRY] == "secret"

def test_failed_save_keeps_no_password_in_the_file(store, config):
    config.write(MARKED); store.error = KeyringLocked()
    assert "KeyringLocked" in session.save_login("schema1", "SCOTT", "secret", "MYDB")
    assert config.section("schema1") == {"user": "SCOTT", "dsn": "MYDB"}

def test_failed_save_of_the_login_already_in_the_file_changes_nothing(store, config):
    text = "[schema1]\nuser = SCOTT\ndsn = MYDB\npassword = secret\n"
    config.write(text); store.error = KeyringLocked()
    assert session.save_login("schema1", "SCOTT", "secret", "MYDB") is None
    assert config.text() == text

def test_forget_removes_section_and_entry(store, config):
    config.write(MARKED); store.entries[ENTRY] = "secret"
    assert session.forget_login("schema1") is None
    assert store.entries == {} and session.read_login("schema1") is None

def test_forget_removes_the_section_even_if_the_store_fails(store, config):
    config.write(MARKED); store.error = KeyringLocked()
    assert "KeyringLocked" in session.forget_login("schema1")
    assert session.read_login("schema1") is None

def test_a_file_that_cannot_be_parsed_is_not_overwritten(config):
    config.write("not an ini file\n")
    assert session.read_login("schema1") is None
    assert session.save_login("schema1", "SCOTT", "secret", "MYDB")
    assert config.text() == "not an ini file\n"
```

- [ ] **Step 2: Run them.** Expected: fail, `session` has no `CONFIG_PATH`.
- [ ] **Step 3: Implement.** Read the file again before every write, so that theme changes are kept. Create `libs/` if it is missing. Leave `save_credentials` in place until Task 4.
- [ ] **Step 4: Run all tests.** Expected: pass. **Commit:** `Read and save logins through the password store`

---

### Task 3: Loading at startup, and moving old passwords

**Files:**
- Modify: `libs/session.py` (`load_saved_credentials`), `HoonyTools.pyw` (the call near line 592 and after `stream_logs()` near line 1871)
- Create: `tests/test_session_startup.py`

**Interfaces:**
- Consumes: `read_login`, `password_store`.
- Produces: `load_saved_credentials() -> list[str]`: one line for the log pane for each login that was moved, could not be moved, or could not be read.

**Rules:** For each schema, a password in the file wins over the marker. If username, DSN and password are all there, it is moved: store, verify, then the file. Credentials go into `schemas` only when all three are known; otherwise the label stays `Not Connected`. Any failure leaves the file as it was.

- [ ] **Step 1: Write the failing tests**

```python
PLAIN = "[schema1]\nuser = SCOTT\ndsn = MYDB\npassword = secret\n"

def test_a_password_in_the_file_is_moved(store, config):
    config.write(PLAIN)
    notices = session.load_saved_credentials()
    assert store.entries == {ENTRY: "secret"}
    assert "secret" not in config.text()
    assert session.get_credentials("schema1")["password"] == "secret"
    assert len(notices) == 1 and "Schema 1" in notices[0] and "secret" not in notices[0]
    assert session.load_saved_credentials() == []

def test_if_the_move_fails_the_file_stays_and_the_login_works(store, config):
    config.write(PLAIN); store.error = KeyringLocked()
    notices = session.load_saved_credentials()
    assert config.text() == PLAIN
    assert session.get_credentials("schema1")["password"] == "secret"
    assert "KeyringLocked" in notices[0]

def test_a_file_that_cannot_be_written_stays_and_the_login_works(config, monkeypatch):
    config.write(PLAIN)
    monkeypatch.setattr(session, "_write_config", raise_permission_error)
    assert len(session.load_saved_credentials()) == 1
    assert config.text() == PLAIN
    assert session.get_credentials("schema1")["password"] == "secret"

def test_an_unreadable_password_leaves_the_schema_disconnected(store, config):
    config.write(MARKED); store.error = KeyringLocked()
    notices = session.load_saved_credentials()
    assert session.get_credentials("schema1") is None
    assert session.get_label("schema1") == "Not Connected"
    assert "KeyringLocked" in notices[0]

def test_a_password_typed_next_to_the_marker_wins(store, config):
    config.write(MARKED + "password = new\n"); store.entries[ENTRY] = "old"
    session.load_saved_credentials()
    assert store.entries == {ENTRY: "new"}
    assert "password" not in config.section("schema1")

@pytest.mark.parametrize(("typed", "meant"), [("p%ss", "p%ss"), ("p%%ss", "p%ss")])
def test_a_percent_sign_in_a_typed_password(store, config, typed, meant):
    config.write(PLAIN.replace("secret", typed))
    session.load_saved_credentials()
    assert store.entries == {ENTRY: meant}

@pytest.mark.parametrize("missing", ["user = SCOTT\n", "dsn = MYDB\n"])
def test_an_incomplete_login_is_left_alone(store, config, missing):
    text = PLAIN.replace(missing, "")
    config.write(text)
    session.load_saved_credentials()
    assert config.text() == text and store.calls == 0
    assert session.get_credentials("schema1") is None

def test_a_file_that_cannot_be_parsed_does_not_stop_the_start(config):
    config.write("not an ini file\n")
    assert len(session.load_saved_credentials()) == 1
```

`raise_permission_error(cfg)` is a helper in this file that raises `PermissionError`.

- [ ] **Step 2: Run them.** Expected: fail, `load_saved_credentials` returns `None`.
- [ ] **Step 3: Implement.** `save_login` cannot do the move as it is: it returns `None` when the store fails and the file already holds the login, but here that needs a line for the log pane. `%`: read as today, and only when configparser raises an `InterpolationError` take the raw value.
- [ ] **Step 4: Show the lines.** In `HoonyTools.pyw`, keep the returned list and log each line with `logger.info` right after `stream_logs()`: the log pane does not exist yet when the logins are loaded.
- [ ] **Step 5: Run all tests.** Expected: pass. **Commit:** `Move saved passwords to the store at startup`

---

### Task 4: The login window

**Files:**
- Modify: `libs/oracle_db_connector.py` (`_show_login_dialog`, `get_db_connection`), `libs/session.py` (remove `save_credentials`)
- Create: `tests/test_login_window.py`

**Interfaces:**
- Consumes: `read_login`, `save_login`, `forget_login`.
- Produces: `_remember_login(schema: str, creds: dict, parent) -> None` in `oracle_db_connector`, called by the window's `submit`.

- [ ] **Step 1: Write the failing tests**

```python
CREDS = {"user": "SCOTT", "password": "secret", "dsn": "MYDB", "save": True}

def test_ticked_saves_the_login(store):
    oracle_db_connector._remember_login("schema1", CREDS, None)
    assert store.entries == {ENTRY: "secret"}

def test_unticked_forgets_the_saved_login(store, config):
    config.write(MARKED); store.entries[ENTRY] = "secret"
    oracle_db_connector._remember_login("schema1", {**CREDS, "save": False}, None)
    assert store.entries == {} and session.read_login("schema1") is None

def test_a_failed_save_is_shown(store, monkeypatch):
    shown = []
    monkeypatch.setattr(oracle_db_connector, "_safe_messagebox", lambda *args, **kwargs: shown.append(args))
    store.error = KeyringLocked()
    oracle_db_connector._remember_login("schema1", CREDS, None)
    assert shown[0][:2] == ("showwarning", "Password not saved")
    assert "secret" not in shown[0][2]
```

- [ ] **Step 2: Run them.** Expected: fail, no `_remember_login`.
- [ ] **Step 3: Implement.** Message: `This login works until you close HoonyTools, but the password was not saved.\n\n{problem}`. A problem from `forget_login` goes to `logger.warning`. The window fills its fields from `read_login`; "Save password" starts ticked when a password was found or `in_store` is true. Remove the window's own `ConfigParser` code, the second save in `get_db_connection`, `save_credentials`, and imports that are no longer used.
- [ ] **Step 4: Check that no other reader is left.** `grep -n "ConfigParser\|config.ini" libs/oracle_db_connector.py` finds nothing.
- [ ] **Step 5: Run all tests.** Expected: pass. **Commit:** `Save logins from the login window in the store`

---

### Task 5: Settings

**Files:**
- Modify: `libs/settings.py` (`_build_connections_panel`, `_validate`, `_save`)
- Create: `tests/test_settings_logins.py`

**Interfaces:**
- Consumes: `SavedLogin`, `read_login`, `save_login`, `forget_login`.
- Produces: `login_change(loaded: SavedLogin | None, user: str, password: str, dsn: str) -> str` in `libs.settings`, returning `"keep"`, `"save"`, `"forget"` or `"incomplete"`. `entry_refs["schema1_loaded"]` and `["schema2_loaded"]` hold what filled the fields.

- [ ] **Step 1: Write the failing test**

```python
READ = SavedLogin("SCOTT", "MYDB", "secret", True, None)
UNREAD = SavedLogin("SCOTT", "MYDB", "", True, "locked")

@pytest.mark.parametrize(("loaded", "fields", "expected"), [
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
])
def test_login_change(loaded, fields, expected):
    assert login_change(loaded, *fields) == expected
```

- [ ] **Step 2: Run it.** Expected: fail, cannot import `login_change`.
- [ ] **Step 3: Implement `login_change`,** then use it:
  - The panel fills the fields from `read_login`. If `problem` is set, a label under the password field says `The saved password could not be read. Leave this empty to keep it.` Give the label to the theme code with the others.
  - `_validate` reports `"incomplete"` with today's message.
  - `_save` acts per schema. `"save"`: `save_login`, `session.set_credentials`, refresh that pane; a problem is shown with `messagebox.showwarning("Password not saved", ...)` in the words of Task 4. `"forget"`: `forget_login`, `session.clear_credentials`. `"keep"`: nothing. After saving, set `entry_refs["schemaN_loaded"]` from `read_login` again, because Apply leaves the window open.
  - On another tab the fields do not exist: `_save` skips the logins and does not write `config.ini`.
- [ ] **Step 4: Check.** `grep -n "'password'" libs/settings.py` finds only the dictionaries for `set_credentials`.
- [ ] **Step 5: Run all tests.** Expected: pass. **Commit:** `Save logins from Settings in the store`

---

### Task 6: Packaging, documents and a run of the real app

**Files:**
- Modify: `build_pkg.py`, `tests/test_build_pkg.py`, `README.md`, `CHANGELOG.md`

**Interfaces:**
- Consumes: `_list_exe_contents` in `build_pkg.py`. PyInstaller's own hook adds `keyring-<version>.dist-info` to the EXE when the app imports `keyring`.

- [ ] **Step 1: Write the failing test.** The `project` fixture's `HoonyTools.pyw` becomes `import keyring\n`. New test: with `print('hello')\n` as the launcher, `cmd_exe()` returns `False`, the output contains `keyring is not in the EXE`, and `dist/` has no EXE. Without it, a build machine that lacks `keyring` would produce an EXE that cannot save passwords.
- [ ] **Step 2: Run it** (expected: the build succeeds, so the test fails), **implement the check, run again.** The error also says `Run pip install -r requirements.txt first.`
- [ ] **Step 3: README.** Recommend the store first. Change: the module list (add `keyring`), the `config.ini` line in the folder tree, "Settings", "Configuring Credentials via Settings", the "Save password" note, and the tip about deleting `config.ini` (now: clear the fields in Settings, which also removes the password from the store). Say that a password typed into the file still works, is moved at the next start, and is not recommended. Name the three stores.
- [ ] **Step 4: CHANGELOG,** under Unreleased: what changed, the move at the first start, the new requirement `keyring`, and that people who share one folder are asked once.
- [ ] **Step 5: Run the real app on Linux** (it opens windows on the screen) with a made-up login (`SCOTT`, `NOWHERE`) in this worktree's `libs/config.ini`, which does not exist before. Check: the password leaves the file; a restart loads it; Settings shows it; OK on the Appearance tab changes nothing; clearing the fields removes section and entry. A connection error for `NOWHERE` is expected. Remove the entry and the file afterwards.
- [ ] **Step 6: Full build on Linux** with `kill_running_processes` replaced (it runs `pkill -f HoonyTools`, which can end the terminal). Check that both ZIPs are created and that `pyi-archive_viewer --recursive --list --brief` on the EXE shows `keyring.backends`.
- [ ] **Step 7: Run all tests, ruff and pyright. Commit:** `Require keyring in the EXE and document saved passwords`

---

## After the merge, with the user

Not part of the pull request:
1. On each machine that has saved logins: `pip install -r requirements.txt`, start the app once, check that both passwords left `libs/config.ini` without printing it, and test both logins. On macOS do this at the screen: the Keychain is locked over SSH.
2. Windows: build the EXE, then save, restart, change and remove a login with it.
3. Release: the user decides on the version number. The README's EXE instructions work again once an EXE is on the releases page.
