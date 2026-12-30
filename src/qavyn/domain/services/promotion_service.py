"""Discounts announced by sellers. They inform the person, and never change a score or a rank."""

from typing import Any

from qavyn.domain.services.price_service import offer_price


def discount(product: dict[str, Any]) -> int | None:
    """Percentage off the earlier price the seller announces. None without a real reduction."""
    old, price = product.get("old_price"), offer_price(product)
    if not old or old <= price:
        return None
    return round(100 * (old - price) / old) or None


def mark_new(products: list[dict[str, Any]], before: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Flag the promotions missing from the previous search, or cheaper than in it. A first search has nothing to compare."""
    known = {(p["offer_id"], p.get("seller_name")): offer_price(p) for p in before or []}
    return [
        {**p, "is_new": before is not None and offer_price(p) < known.get((p["offer_id"], p.get("seller_name")), float("inf"))}
        for p in products
    ]
