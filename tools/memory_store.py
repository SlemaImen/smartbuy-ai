"""Local, single-user memory: favorites, search history and preferences (SQLite)."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.database import Database
from tools.purchase_store import PurchaseStore

HISTORY_LIMIT = 20

_SCHEMA = """
CREATE TABLE IF NOT EXISTS favorites (
    offer_id TEXT PRIMARY KEY, product TEXT NOT NULL, added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL,
    result TEXT NOT NULL, searched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prices (
    offer_id TEXT NOT NULL, date TEXT NOT NULL, price REAL NOT NULL, seller TEXT,
    PRIMARY KEY (offer_id, date)
);
CREATE TABLE IF NOT EXISTS targets (offer_id TEXT PRIMARY KEY, price REAL NOT NULL);
CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


class MemoryStore(Database):
    def __init__(self, path: str | Path | None = None):
        super().__init__(path)
        with closing(self._connect()) as db:
            new = not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'prices'").fetchone()
            db.executescript(_SCHEMA)
        if new:
            # Prices seen before this table existed are real observations too.
            for (saved,) in self._read("SELECT result FROM history"):
                self.record_prices(json.loads(saved).get("recommendations", []))
            self.record_prices([json.loads(saved) for (saved,) in self._read("SELECT product FROM favorites")])

    @property
    def checkpoint_path(self) -> Path:
        """Where the workflow saves unfinished conversations."""
        return self.path.with_name(f"{self.path.stem}-checkpoints.db")

    def add_favorite(self, product: dict[str, Any]) -> None:
        self._write(
            "INSERT OR REPLACE INTO favorites VALUES (?, ?, ?)",
            (product["offer_id"], json.dumps(product, default=str), _now()),
        )
        self.record_prices([product])

    def remove_favorite(self, offer_id: str) -> None:
        self._write("DELETE FROM favorites WHERE offer_id = ?", (offer_id,))
        self._write("DELETE FROM targets WHERE offer_id = ?", (offer_id,))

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
        self.record_prices(result.get("recommendations", []))
        self._write(
            "DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT ?)",
            (HISTORY_LIMIT,),
        )

    # ── Prices ──────────────────────────────────────────────────────────

    def record_prices(self, products: list[dict[str, Any]]) -> None:
        """Keep the dated price, without shipping, of offers that were really seen."""
        rows = [
            (p["offer_id"], p["collected_at"][:19], round(p["total_price"] - (p.get("shipping_cost") or 0), 2), p.get("seller_name"))
            for p in products if p.get("collected_at")
        ]
        self._record(rows)

    def record_price(self, offer_id: str, point: dict[str, Any]) -> None:
        self._record([(offer_id, point["date"][:19], point["price"], point.get("seller"))])

    def _record(self, rows: list[tuple]) -> None:
        with closing(self._connect()) as db, db:
            db.executemany("INSERT OR IGNORE INTO prices VALUES (?, ?, ?, ?)", rows)

    def price_history(self, offer_id: str, seller: str | None = None) -> list[dict[str, Any]]:
        """Recorded prices, oldest first. Two sellers of one product are never mixed when `seller` is given."""
        rows = self._read("SELECT date, price, seller FROM prices WHERE offer_id = ? ORDER BY date", (offer_id,))
        return [
            {"date": date, "price": price, "seller": sold_by}
            for date, price, sold_by in rows if seller is None or sold_by == seller
        ]

    def alerts(self) -> list[dict[str, Any]]:
        """Saved products whose last recorded price is at or below the target."""
        reached = []
        for product in self.favorites():
            target = self.target(product["offer_id"])
            history = target and self.price_history(product["offer_id"], product.get("seller_name"))
            if history and history[-1]["price"] <= target:
                reached.append(product)
        return reached

    def drops(self) -> list[dict[str, Any]]:
        """Saved products whose last recorded price is below the one before."""
        found = []
        for product in self.favorites():
            history = self.price_history(product["offer_id"], product.get("seller_name"))
            if len(history) >= 2 and history[-1]["price"] < history[-2]["price"]:
                found.append({"product": product, "before": history[-2]["price"], "now": history[-1]["price"]})
        return found

    def set_target(self, offer_id: str, price: float | None) -> None:
        if price:
            self._write("INSERT OR REPLACE INTO targets VALUES (?, ?)", (offer_id, price))
        else:
            self._write("DELETE FROM targets WHERE offer_id = ?", (offer_id,))

    def target(self, offer_id: str) -> float | None:
        rows = self._read("SELECT price FROM targets WHERE offer_id = ?", (offer_id,))
        return rows[0][0] if rows else None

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
        PurchaseStore(self.path).clear()
        with closing(self._connect()) as db, db:
            for table in ("favorites", "history", "preferences", "prices", "targets"):
                db.execute(f"DELETE FROM {table}")
        if self.checkpoint_path.exists():
            with closing(sqlite3.connect(self.checkpoint_path, timeout=10)) as db, db:
                known = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                for table in {"checkpoints", "writes"} & known:
                    db.execute(f"DELETE FROM {table}")
