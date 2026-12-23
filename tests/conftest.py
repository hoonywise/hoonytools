"""Shared fixtures. No test may touch the real credential store."""

import sys
from pathlib import Path

import keyring
import pytest
from keyring.backend import KeyringBackend

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class MemoryStore(KeyringBackend):
    """A credential store in memory. Set `error` to make every call fail."""

    priority = 1  # pyright: ignore[reportAssignmentType]

    def __init__(self):
        super().__init__()
        self.entries: dict[tuple[str, str], str] = {}
        self.error: Exception | None = None
        self.calls = 0

    def _use(self):
        self.calls += 1
        if self.error:
            raise self.error

    def get_password(self, service, username):
        self._use()
        return self.entries.get((service, username))

    def set_password(self, service, username, password):
        self._use()
        self.entries[(service, username)] = password

    def delete_password(self, service, username):
        self._use()
        del self.entries[(service, username)]


@pytest.fixture(autouse=True)
def store():
    """A new, empty store for each test. The real one is never put back."""
    memory = MemoryStore()
    keyring.set_keyring(memory)
    return memory
