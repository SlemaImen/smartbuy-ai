"""What a name, an email address and a password must respect. Plain rules, no storage."""

import re

MIN_PASSWORD, MAX_PASSWORD = 10, 128
MAX_EMAIL, MIN_NAME, MAX_NAME = 254, 2, 80

_EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")
# Long enough to pass the length rule, and still among the first ones an attacker tries.
_COMMON = ("password", "motdepasse", "passwort", "azerty", "qwerty", "123456", "abcdef", "letmein", "qavyn", "iloveyou")


def clean_email(text: str) -> str | None:
    """The address in one canonical form, or None if it is not one."""
    email = text.strip().lower()
    return email if len(email) <= MAX_EMAIL and _EMAIL.fullmatch(email) else None


def clean_name(text: str) -> str | None:
    name = " ".join(text.split())
    return name if MIN_NAME <= len(name) <= MAX_NAME and name.isprintable() else None


def password_problem(password: str, email: str = "") -> str | None:
    """Code of the first rule the password breaks, or None."""
    lowered, local = password.lower(), email.lower().partition("@")[0]
    if len(password) < MIN_PASSWORD:
        return "password_short"
    if len(password) > MAX_PASSWORD:
        return "password_long"
    if len(set(password)) < 5:
        return "password_common"
    if len(local) >= 4 and local in lowered:
        return "password_email"
    # What is left once the well-known part is removed must stand on its own.
    if any(word in lowered and len(lowered.replace(word, "")) < 6 for word in _COMMON):
        return "password_common"
    return None


def password_strength(password: str, email: str = "") -> int:
    """0 (refused) to 4 (excellent). Length counts more than exotic characters."""
    if password_problem(password, email):
        return 0
    kinds = sum(bool(re.search(p, password)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z\d]"))
    return min(4, 1 + (len(password) >= 14) + (len(password) >= 18) + (kinds >= 3))
