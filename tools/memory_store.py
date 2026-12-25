"""Local, single-user memory: favorites, search history and preferences (SQLite)."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "smartbuy.db"
HISTORY_LIMIT = 20

_SCHEMA = """
CREATE TABLE IF NOT EXISTS favorites (
    offer_id TEXT PRIMARY KEY, product TEXT NOT NULL, added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL,
    result TEXT NOT NULL, searched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


class MemoryStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.getenv("SMARTBUY_DB") or DEFAULT_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript(_SCHEMA)

    @property
    def checkpoint_path(self) -> Path:
        """Where the workflow saves unfinished conversations."""
        return self.path.with_name(f"{self.path.stem}-checkpoints.db")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def _write(self, sql: str, args: tuple = ()) -> None:
        with closing(self._connect()) as db, db:
            db.execute(sql, args)

    def _read(self, sql: str, args: tuple = ()) -> list[tuple]:
        with closing(self._connect()) as db:
            return db.execute(sql, args).fetchall()

    def add_favorite(self, product: dict[str, Any]) -> None:
        self._write(
            "INSERT OR REPLACE INTO favorites VALUES (?, ?, ?)",
            (product["offer_id"], json.dumps(product, default=str), _now()),
        )

    def remove_favorite(self, offer_id: str) -> None:
        self._write("DELETE FROM favorites WHERE offer_id = ?", (offer_id,))

    def favorites(self) -> list[dict[str, Any]]:
        rows = self._read("SELECT product, added_at FROM favorites ORDER BY added_at DESC, rowid DESC")
        return [{**json.loads(product), "added_at": added_at} for product, added_at in rows]

    def favorite_ids(self) -> set[str]:
        return {row[0] for row in self._read("SELECT offer_id FROM favorites")}

    def add_search(self, query: str, result: dict[str, Any]) -> None:
        self._write(
            "INSERT INTO history (query, result, searched_at) VALUES (?, ?, ?)",
            (query, json.dumps(result, default=str), _now()),
        )
        self._write(
            "DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT ?)",
            (HISTORY_LIMIT,),
        )

    def history(self, limit: int = 5) -> list[dict[str, Any]]:
        rows = self._read(
            "SELECT query, result, searched_at FROM history ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [{"query": q, "result": json.loads(r), "date": d} for q, r, d in rows]

    def set_preferences(self, values: dict[str, Any]) -> None:
        with closing(self._connect()) as db, db:
            db.executemany(
                "INSERT OR REPLACE INTO preferences VALUES (?, ?)",
                [(key, json.dumps(value)) for key, value in values.items()],
            )

    def clear_preferences(self) -> None:
        self._write("DELETE FROM preferences")

    def preferences(self) -> dict[str, Any]:
        return {key: json.loads(value) for key, value in self._read("SELECT key, value FROM preferences")}

    def clear_all(self) -> None:
        with closing(self._connect()) as db, db:
            for table in ("favorites", "history", "preferences"):
                db.execute(f"DELETE FROM {table}")
        if self.checkpoint_path.exists():
            with closing(sqlite3.connect(self.checkpoint_path, timeout=10)) as db, db:
                known = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                for table in {"checkpoints", "writes"} & known:
                    db.execute(f"DELETE FROM {table}")
