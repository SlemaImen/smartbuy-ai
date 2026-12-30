"""Small SQLite helper shared by the local stores."""

import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from qavyn.config.settings import PROJECT_ROOT
from qavyn.infrastructure import demo

DEFAULT_PATH = PROJECT_ROOT / "data" / "smartbuy.db"


def database_path(path: str | Path | None = None) -> Path:
    if path is None and demo.enabled():
        # A shared database would show one visitor's data to the others.
        raise RuntimeError("In demo mode, each visitor needs their own database")
    # The name dates from before QAVYN; keeping it keeps everyone's data.
    return Path(path or os.getenv("QAVYN_DB") or os.getenv("SMARTBUY_DB") or DEFAULT_PATH)


def accounts_path() -> Path:
    """Accounts and login sessions, next to the default database."""
    return database_path().with_name("accounts.db")


def user_database_path(user_id: str) -> Path:
    """The private database of one person. Only the server chooses `user_id`, from the login session."""
    if not re.fullmatch(r"[0-9a-f]{32}", user_id):
        raise ValueError("Not an account identifier")
    return accounts_path().parent / "users" / f"{user_id}.db"


class Database:
    def __init__(self, path: str | Path | None = None):
        self.path = database_path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def _write(self, sql: str, args: tuple = ()) -> int:
        """Run one statement in a transaction and return the number of rows it changed."""
        with closing(self._connect()) as db, db:
            return db.execute(sql, args).rowcount

    def _read(self, sql: str, args: tuple = ()) -> list[tuple]:
        with closing(self._connect()) as db:
            return db.execute(sql, args).fetchall()
