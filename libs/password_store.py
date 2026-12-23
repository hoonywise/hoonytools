"""
Saved passwords in the credential store of the operating system.

Credential Manager on Windows, Keychain on macOS, the Secret Service (KWallet,
GNOME Keyring) on Linux. This is the only module that uses the keyring package.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from types import ModuleType

SERVICE = "HoonyTools"


class StoreError(Exception):
    """The credential store could not be used. The text is safe to show."""


@contextmanager
def _keyring() -> Iterator[ModuleType]:
    """Give access to keyring, and turn every failure into a StoreError.

    Only the kind of an error is passed on. Its text is not, because nothing
    guarantees that it holds no password. Catching keyring's own errors is not
    enough: on Windows it lets errors of pywin32 through.
    """
    try:
        import keyring
    except Exception:  # noqa: BLE001 - a broken install must not stop the app
        raise StoreError("The keyring package is not installed or does not load.") from None
    try:
        yield keyring
    except StoreError:
        raise
    except Exception as e:  # noqa: BLE001 - see above, pywin32 has its own errors
        raise StoreError(f"The credential store is not available ({type(e).__name__}).") from None


def entry_name(user: str, dsn: str) -> str:
    """Return the name of a login's entry. Oracle ignores case in both parts."""
    return f"{user.strip()}@{dsn.strip()}".upper()


def get_password(user: str, dsn: str) -> str | None:
    """Return the saved password of a login, or None if there is no entry."""
    with _keyring() as keyring:
        return keyring.get_password(SERVICE, entry_name(user, dsn))


def set_password(user: str, dsn: str, password: str) -> None:
    """Save the password of a login, and check that it can be read back."""
    name = entry_name(user, dsn)
    with _keyring() as keyring:
        keyring.set_password(SERVICE, name, password)
        if keyring.get_password(SERVICE, name) != password:
            raise StoreError("The credential store did not keep the password.")


def delete_password(user: str, dsn: str) -> None:
    """Delete the entry of a login. A missing entry is not an error."""
    name = entry_name(user, dsn)
    with _keyring() as keyring:
        # Look first: keyring raises the same error for "missing" and "failed"
        if keyring.get_password(SERVICE, name) is not None:
            keyring.delete_password(SERVICE, name)
