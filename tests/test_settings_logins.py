"""Tests for what Settings does with the logins on the Connections tab."""

import pytest

from libs.session import SavedLogin
from libs.settings import login_change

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
