"""Cart, checkouts, authorizations, orders and audit log (SQLite). Never holds card data."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from qavyn.domain.entities.order import MAX_QUANTITY, Authorization, CartItem, CheckoutSession, Order, now
from qavyn.infrastructure.persistence.sqlite.database import Database

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cart (offer_id TEXT PRIMARY KEY, item TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checkouts (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS authorizations (
    id TEXT PRIMARY KEY, checkout_id TEXT NOT NULL, data TEXT NOT NULL, used_at TEXT
);
CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, checkout_id TEXT NOT NULL UNIQUE, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, event TEXT NOT NULL,
    checkout_id TEXT NOT NULL, data TEXT NOT NULL
);
"""


class PurchaseStore(Database):
    def __init__(self, path: str | Path | None = None):
        super().__init__(path)
        with closing(self._connect()) as db:
            db.executescript(_SCHEMA)

    # ── Cart ────────────────────────────────────────────────────────────

    def cart(self) -> list[CartItem]:
        return [CartItem.model_validate_json(item) for (item,) in self._read("SELECT item FROM cart ORDER BY rowid")]

    def add(self, product: dict[str, Any]) -> CartItem:
        """Add a product, or one more of it at the price just seen."""
        known = next((i for i in self.cart() if i.offer_id == product["offer_id"]), None)
        quantity = min(known.quantity + 1, MAX_QUANTITY) if known else 1
        item = CartItem.from_product(product, quantity)
        self._write(
            "INSERT INTO cart VALUES (?, ?) ON CONFLICT (offer_id) DO UPDATE SET item = excluded.item",
            (item.offer_id, item.model_dump_json()),
        )
        return item

    def set_quantity(self, offer_id: str, quantity: int) -> None:
        item = next((i for i in self.cart() if i.offer_id == offer_id), None)
        if item:
            changed = CartItem.model_validate({**item.model_dump(), "quantity": quantity})
            self._write("UPDATE cart SET item = ? WHERE offer_id = ?", (changed.model_dump_json(), offer_id))

    def remove(self, offer_id: str) -> None:
        self._write("DELETE FROM cart WHERE offer_id = ?", (offer_id,))

    # ── Checkout and authorization ──────────────────────────────────────

    def save_checkout(self, checkout: CheckoutSession) -> None:
        self._write("INSERT INTO checkouts VALUES (?, ?)", (checkout.id, checkout.model_dump_json()))

    def checkout(self, checkout_id: str) -> CheckoutSession | None:
        rows = self._read("SELECT data FROM checkouts WHERE id = ?", (checkout_id,))
        return CheckoutSession.model_validate_json(rows[0][0]) if rows else None

    def save_authorization(self, authorization: Authorization) -> None:
        self._write(
            "INSERT INTO authorizations VALUES (?, ?, ?, NULL)",
            (authorization.id, authorization.checkout_id, authorization.model_dump_json()),
        )

    def authorization(self, authorization_id: str) -> Authorization | None:
        rows = self._read("SELECT data FROM authorizations WHERE id = ?", (authorization_id,))
        return Authorization.model_validate_json(rows[0][0]) if rows else None

    def use_authorization(self, authorization_id: str) -> bool:
        """True for the first caller only, even if two run at the same time."""
        return self._write(
            "UPDATE authorizations SET used_at = ? WHERE id = ? AND used_at IS NULL", (now().isoformat(), authorization_id)
        ) == 1

    # ── Orders ──────────────────────────────────────────────────────────

    def create_order(self, order: Order) -> bool:
        """False if this checkout already has an order."""
        try:
            self._write("INSERT INTO orders VALUES (?, ?, ?)", (order.id, order.checkout_id, order.model_dump_json()))
        except sqlite3.IntegrityError:
            return False
        return True

    def save_order(self, order: Order) -> Order:
        order.updated_at = now()
        self._write("UPDATE orders SET data = ? WHERE id = ?", (order.model_dump_json(), order.id))
        return order

    def orders(self) -> list[Order]:
        rows = self._read("SELECT data FROM orders ORDER BY rowid DESC")
        return [Order.model_validate_json(data) for (data,) in rows]

    def count_orders(self) -> int:
        return self._read("SELECT COUNT(*) FROM orders")[0][0]

    def order(self, order_id: str) -> Order | None:
        rows = self._read("SELECT data FROM orders WHERE id = ?", (order_id,))
        return Order.model_validate_json(rows[0][0]) if rows else None

    def order_of(self, checkout_id: str) -> Order | None:
        rows = self._read("SELECT data FROM orders WHERE checkout_id = ?", (checkout_id,))
        return Order.model_validate_json(rows[0][0]) if rows else None

    # ── Audit ───────────────────────────────────────────────────────────

    def add_audit(self, event: str, checkout_id: str, data: dict[str, Any]) -> None:
        self._write(
            "INSERT INTO audit (at, event, checkout_id, data) VALUES (?, ?, ?, ?)",
            (now().isoformat(timespec="seconds"), event, checkout_id, json.dumps(data)),
        )

    def audit(self, checkout_id: str | None = None) -> list[dict[str, Any]]:
        where, args = ("WHERE checkout_id = ?", (checkout_id,)) if checkout_id else ("", ())
        rows = self._read(f"SELECT at, event, checkout_id, data FROM audit {where} ORDER BY id", args)
        return [{"at": at, "event": event, "checkout_id": c, "data": json.loads(data)} for at, event, c, data in rows]

    def clear(self) -> None:
        with closing(self._connect()) as db, db:
            for table in ("cart", "checkouts", "authorizations", "orders", "audit"):
                db.execute(f"DELETE FROM {table}")
