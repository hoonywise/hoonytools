"""Made-up logins shared by the tests."""

ENTRY = ("HoonyTools", "SCOTT@MYDB")
MARKED = "[schema1]\nuser = SCOTT\ndsn = MYDB\npassword_saved = credential store\n"
PLAIN = "[schema1]\nuser = SCOTT\ndsn = MYDB\npassword = secret\n"
CREDS = {"user": "SCOTT", "password": "secret", "dsn": "MYDB", "save": True}
