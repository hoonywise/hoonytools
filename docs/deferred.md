# Deferred

Known and left for later. Remove a line when it is done.

| Since | Where | What |
|---|---|---|
| PR #39 | `libs/oracle_db_connector.py`, `_prompt_for_credentials` | A tool that asks for a login from a background thread waits 30 seconds in total. If the login window, a question of the credential store or the "Password not saved" message takes longer, the tool gives up and the login is not used. The limit is older than PR #39. |
| PR #39 | `libs/session.py`, `forget_login` | If the store is locked while a login is removed, its password stays there. The log says so, but the app cannot try again. Until then: delete the `HoonyTools` entry in the credential store by hand. |
| PR #39 | `libs/password_store.py` | On Windows, `keyring` can keep the previous password as a second entry after a change. It is not used, and goes when the login is removed. |
| PR #39 | `libs/password_store.py` | Someone who set up `keyring` with a backend that writes plain text gets just that. HoonyTools does not check which backend is in use. |
| PR #39 | `libs/settings.py` | On Linux, the OK button of Settings is partly below the edge of the window until you scroll or enlarge it. Older than PR #39. |
