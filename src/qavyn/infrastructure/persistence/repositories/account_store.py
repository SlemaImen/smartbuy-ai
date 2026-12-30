"""Accounts, login sessions, one-time codes and application settings (SQLite).

Passwords, codes and cookie tokens are only stored as hashes.
"""

import sqlite3
import time
from contextlib import closing
from pathlib import Path

from qavyn.domain.entities.user import Role, User
from qavyn.infrastructure.persistence.sqlite.database import Database, accounts_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    verified INTEGER NOT NULL DEFAULT 0, disabled INTEGER NOT NULL DEFAULT 0,
    terms_accepted_at REAL NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users (id), remember INTEGER NOT NULL,
    created_at REAL NOT NULL, expires_at REAL NOT NULL,
    ticket_hash TEXT UNIQUE, ticket_expires_at REAL, token_hash TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS codes (
    user_id TEXT NOT NULL REFERENCES users (id), purpose TEXT NOT NULL, code_hash TEXT NOT NULL,
    expires_at REAL NOT NULL, tries INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, purpose)
);
CREATE TABLE IF NOT EXISTS attempts (kind TEXT NOT NULL, subject TEXT NOT NULL, at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS attempts_by_subject ON attempts (kind, subject, at);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
_USER = "users.id, email, name, role, verified, disabled, users.created_at"


def _user(row: tuple) -> User:
    return User(**dict(zip(("id", "email", "name", "role", "verified", "disabled", "created_at"), row)))


class AccountStore(Database):
    def __init__(self, path: str | Path | None = None):
        super().__init__(path or accounts_path())
        with closing(self._connect()) as db:
            db.executescript(_SCHEMA)

    # ── Users ───────────────────────────────────────────────────────────

    def add_user(self, user: User, password_hash: str) -> bool:
        """False if the email address already has an account."""
        try:
            self._write(
                "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user.id, user.email, user.name, password_hash, user.role, user.verified, user.disabled,
                 user.created_at, user.created_at),
            )
        except sqlite3.IntegrityError:
            return False
        return True

    def user(self, user_id: str) -> User | None:
        rows = self._read(f"SELECT {_USER} FROM users WHERE id = ?", (user_id,))
        return _user(rows[0]) if rows else None

    def user_by_email(self, email: str) -> User | None:
        rows = self._read(f"SELECT {_USER} FROM users WHERE email = ?", (email,))
        return _user(rows[0]) if rows else None

    def users(self, search: str = "") -> list[User]:
        rows = self._read(
            f"SELECT {_USER} FROM users WHERE instr(email, ?1) OR instr(lower(name), ?1) ORDER BY created_at DESC",
            (search.strip().lower(),),
        )
        return [_user(row) for row in rows]

    def password_hash(self, user_id: str) -> str | None:
        rows = self._read("SELECT password_hash FROM users WHERE id = ?", (user_id,))
        return rows[0][0] if rows else None

    def set_password_hash(self, user_id: str, password_hash: str) -> None:
        self._write("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))

    def set_name(self, user_id: str, name: str) -> None:
        self._write("UPDATE users SET name = ? WHERE id = ?", (name, user_id))

    def set_verified(self, user_id: str) -> None:
        self._write("UPDATE users SET verified = 1 WHERE id = ?", (user_id,))

    def set_role(self, user_id: str, role: Role) -> bool:
        """False if it would leave the application without an administrator."""
        return self._write(
            "UPDATE users SET role = ?1 WHERE id = ?2 AND (?1 = 'admin' OR role != 'admin' OR EXISTS "
            "(SELECT 1 FROM users WHERE role = 'admin' AND NOT disabled AND id != ?2))", (role, user_id),
        ) == 1

    def set_disabled(self, user_id: str, disabled: bool) -> bool:
        """False if it would leave the application without an administrator."""
        return self._write(
            "UPDATE users SET disabled = ?1 WHERE id = ?2 AND (NOT ?1 OR role != 'admin' OR EXISTS "
            "(SELECT 1 FROM users WHERE role = 'admin' AND NOT disabled AND id != ?2))", (disabled, user_id),
        ) == 1

    # ── Login sessions ──────────────────────────────────────────────────

    def add_session(
        self, session_id: str, user_id: str, remember: bool, expires_at: float, ticket_hash: str, ticket_expires_at: float,
    ) -> None:
        now = time.time()
        self._write("DELETE FROM sessions WHERE expires_at < ?", (now,))
        self._write(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
            (session_id, user_id, remember, now, expires_at, ticket_hash, ticket_expires_at),
        )

    def user_of_session(self, session_id: str) -> User | None:
        rows = self._read(
            f"SELECT {_USER} FROM sessions JOIN users ON users.id = user_id "
            "WHERE sessions.id = ? AND expires_at > ? AND NOT disabled", (session_id, time.time()),
        )
        return _user(rows[0]) if rows else None

    def use_ticket(self, ticket_hash: str, token_hash: str) -> tuple[bool, float] | None:
        """Turn a ticket into a cookie token, once. Returns whether to remember, and until when."""
        now = time.time()
        used = self._write(
            "UPDATE sessions SET token_hash = ?, ticket_hash = NULL "
            "WHERE ticket_hash = ? AND ticket_expires_at > ? AND expires_at > ?", (token_hash, ticket_hash, now, now),
        )
        if not used:
            return None
        rows = self._read("SELECT remember, expires_at FROM sessions WHERE token_hash = ?", (token_hash,))
        return (bool(rows[0][0]), rows[0][1]) if rows else None

    def session_of_token(self, token_hash: str) -> str | None:
        rows = self._read("SELECT id FROM sessions WHERE token_hash = ? AND expires_at > ?", (token_hash, time.time()))
        return rows[0][0] if rows else None

    def end_session(self, session_id: str) -> None:
        self._write("DELETE FROM sessions WHERE id = ?", (session_id,))

    def end_sessions(self, user_id: str, keep: str = "") -> None:
        self._write("DELETE FROM sessions WHERE user_id = ? AND id != ?", (user_id, keep))

    def active_users(self) -> int:
        """People with an open login session."""
        return self._read("SELECT COUNT(DISTINCT user_id) FROM sessions WHERE expires_at > ?", (time.time(),))[0][0]

    # ── One-time codes ──────────────────────────────────────────────────

    def save_code(self, user_id: str, purpose: str, code_hash: str, expires_at: float) -> None:
        self._write("INSERT OR REPLACE INTO codes VALUES (?, ?, ?, ?, 0)", (user_id, purpose, code_hash, expires_at))

    def try_code(self, user_id: str, purpose: str, max_tries: int) -> str | None:
        """Hash of the pending code. Each call counts as a try, even if two run at the same time."""
        counted = self._write(
            "UPDATE codes SET tries = tries + 1 WHERE user_id = ? AND purpose = ? AND expires_at > ? AND tries < ?",
            (user_id, purpose, time.time(), max_tries),
        )
        if not counted:
            return None
        rows = self._read("SELECT code_hash FROM codes WHERE user_id = ? AND purpose = ?", (user_id, purpose))
        return rows[0][0] if rows else None

    def use_code(self, user_id: str, purpose: str, code_hash: str) -> bool:
        """True for the first caller only."""
        return self._write(
            "DELETE FROM codes WHERE user_id = ? AND purpose = ? AND code_hash = ?", (user_id, purpose, code_hash),
        ) == 1

    # ── Attempts ────────────────────────────────────────────────────────

    def take_attempt(self, kind: str, subject: str, limit: int, window: float) -> bool:
        """Count one attempt. False when the limit is reached; refused attempts do not extend the wait."""
        now = time.time()
        self._write("DELETE FROM attempts WHERE at < ?", (now - 86400,))
        return self._write(
            "INSERT INTO attempts SELECT ?1, ?2, ?3 WHERE "
            "(SELECT COUNT(*) FROM attempts WHERE kind = ?1 AND subject = ?2 AND at > ?4) < ?5",
            (kind, subject, now, now - window, limit),
        ) == 1

    def forget_attempts(self, kind: str, subject: str) -> None:
        self._write("DELETE FROM attempts WHERE kind = ? AND subject = ?", (kind, subject))

    # ── Application settings ────────────────────────────────────────────

    def setting(self, key: str, default: str) -> str:
        rows = self._read("SELECT value FROM settings WHERE key = ?", (key,))
        return rows[0][0] if rows else default

    def set_setting(self, key: str, value: str) -> None:
        self._write("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))
