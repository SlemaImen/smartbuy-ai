"""Small SQLite helper shared by the local stores."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from services import demo

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "smartbuy.db"


def database_path(path: str | Path | None = None) -> Path:
    if path is None and demo.enabled():
        # A shared database would show one visitor's data to the others.
        raise RuntimeError("In demo mode, each visitor needs their own database")
    # The name dates from before Shopilot; keeping it keeps everyone's data.
    return Path(path or os.getenv("SHOPILOT_DB") or os.getenv("SMARTBUY_DB") or DEFAULT_PATH)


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
