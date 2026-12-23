# Saved passwords in the credential store

Status: approved on 2026-12-22 (approach A).

## Why
HoonyTools saves the Oracle passwords as plain text in `libs/config.ini`. A file like that gets copied, synced and bundled by accident. The operating system has a place made for this: Credential Manager on Windows, Keychain on macOS, the Secret Service (KWallet, GNOME Keyring) on Linux.

## Goals
- No password in `config.ini` on a machine where the credential store works.
- The same windows and the same steps for the user as today.
- The app always starts, with or without the store.

## Not goals
- Changing how the app connects, or the theme settings in `config.ini`.
- Sharing entries with other programs.

**It has failed if** someone is locked out of a login that worked before, or a password is lost while it is moved.

## Approaches
| | What it means | Outcome |
|---|---|---|
| A. The app saves to the credential store itself | Same windows; adds the `keyring` package | **Chosen**: nobody has to know that the store exists |
| B. `password = store:NAME` in the file | Each user creates the entry by hand | Rejected: the app has its own windows for passwords |
| C. No saved passwords | A login at every start | Rejected: the object panes load at startup with the saved login |

## What the user sees
**Saving.** "Save password" in the login window, and OK or Apply in Settings, put the password in the store. The file then looks like this:

```ini
[schema1]
user = SCOTT
dsn = MYDB
password_saved = credential store
```

**First start after the update.** A password still in the file is moved without asking: write it to the store, read it back, compare, and only then take it out of the file. The log pane shows one line for each login moved. If any step fails, the file stays as it is and the login works as before.

**The store cannot be read** (locked, access refused, entry gone, `keyring` not installed). The app starts, the object pane stays empty and the log pane says why. The first tool that needs the login opens the login window with the username and DSN filled in.

**The store cannot be written.** The login works until the app is closed. A message says that the password was not saved. It is never written to the file instead.

**Settings.**
- The password fields are filled from the store, and "Show password" stays.
- If a saved password cannot be read, its field is empty with a note next to it. OK then keeps the saved one, as long as the username and DSN are unchanged. Today an empty field would block OK.
- Clearing all three fields of a schema removes the login and its entry.
- OK or Apply on another tab does not touch the logins.

**Removing.** Unticking "Save password" at the next login removes the login from the file and its entry from the store.

## Rules
- Entries belong to the service `HoonyTools` and are named `USER@DSN` in capitals, for example `SCOTT@MYDB`. The same username on two databases has two entries, and two copies of the app on one machine share an entry only when they use the same login.
- An entry is deleted only if the other schema does not use it. When a schema changes to another username or DSN, its old entry goes by the same rule.
- The store is only asked when the file says that a password is saved there, or when one is being saved, moved or removed. Someone who never saves a password never sees a prompt from the store.
- Messages and logs name the kind of error, never a password.
- A password typed into the file by hand still works and is moved at the next start. The README describes this as not recommended.

## How it is built
- A new module, `libs/password_store.py`, is the only code that uses `keyring`. It imports it on first use, and turns every failure into "not available". On Windows, `keyring` lets some raw `pywin32` errors through, so it catches more than keyring's own error types.
- `libs/session.py` becomes the only code that reads or writes the login sections. Today the login window, Settings and `session.py` each do it themselves.
- `keyring` is added to `requirements.txt`. PyInstaller already has a hook for it.
- README and CHANGELOG are updated, including the README tip that says to delete `config.ini` to reset a login: that would leave the entry in the store.

## Known effects
- **Shared folder.** People who start the app from one shared folder also share its `config.ini`. The first person to start the new version moves the saved password into their own store, and the others are asked once.
- **Going back to an older version.** It finds no password in the file and asks for the login.
- **macOS.** The Keychain may ask for permission again after Python is updated.
- **Over SSH.** The store is often locked there. The app then asks for the login.

## Testing
- Automatic, with a stand-in store: saving, loading, moving, removing, both schemas using one login, and each way the store can fail.
- By hand on Linux, macOS and Windows: save, restart, change, remove. The login itself is tested on a real database.
- The built EXE on Windows: save, restart, and check that the password is not in the file.

## Left to the builder
The wording of the messages, the names of functions, and how the login sections are kept apart from the theme sections when the file is written.


## Changed while building
- **Two passwords for one login are never merged.** If the two schemas, or the file and the store, have different passwords for the same login, nothing is moved and the log pane says so. Settings refuses to save two different ones.
- **A store that is only locked does not make the app forget a login.** If the store fails while a login is saved again and cannot tell what it holds, the saved password stays as it is. An outdated password is dropped only if it is known to be outdated.
- **A save that fails halfway is undone,** in the store as well.
- **OK in Settings with unchanged fields** writes nothing, except that it moves a password that is still in the file. The session takes the login that is shown.
