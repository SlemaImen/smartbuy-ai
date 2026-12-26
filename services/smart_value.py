"""Optional scoring model: requirement match, quality, total price, seller trust and reviews.

It reorders the eligible offers after the usual engines, whose scores it reuses. As in those engines,
a criterion no offer documents is ignored, and an offer that alone lacks it gets a neutral 50.
"""

from typing import Any

from config.stores import sold_by
from models.customer_request import CustomerRequest
from models.product import NormalizedProduct, ScoredProduct, SmartValue
from services.trust_analysis import find_store
from services.utility_agent import MISSING_DATA_SCORE, UtilityAgent

DEFAULT_SMART_WEIGHTS = {"match": 0.35, "quality": 0.20, "price": 0.20, "trust": 0.15, "reviews": 0.10}


def smart_weights(preferences: dict[str, Any]) -> dict[str, float]:
    weights = {name: float(preferences.get(f"sv_{name}", w)) for name, w in DEFAULT_SMART_WEIGHTS.items()}
    total = sum(weights.values())
    return {name: w / total for name, w in weights.items()} if total else dict(DEFAULT_SMART_WEIGHTS)


def _match(p: NormalizedProduct, request: CustomerRequest, preferences: dict[str, Any]) -> float | None:
    """Share of the wishes the offer is known to meet; an undocumented one counts for half."""
    limits, name = request.hard_constraints, p.name.lower()
    checks: list[bool | None] = []
    if limits.min_ram_gb:
        checks.append(None if p.ram_gb is None else p.ram_gb >= limits.min_ram_gb)
    if limits.min_storage_gb:
        checks.append(None if p.storage_gb is None else p.storage_gb >= limits.min_storage_gb)
    if limits.storage_type:
        checks.append(None if p.storage_type is None else p.storage_type.upper() == limits.storage_type.upper())
    if limits.condition:
        checks.append(None if p.condition is None else p.condition == limits.condition)
    if brands := request.brands or preferences.get("brands"):
        checks.append(any(b.lower() == (p.brand or "").lower() or b.lower() in name for b in brands))
    if stores := request.stores or preferences.get("stores"):
        checks.append(sold_by(p.seller_name, stores))
    if not checks:
        return None
    return round(100 * sum(0.5 if c is None else float(c) for c in checks) / len(checks), 2)


def _trust(p: NormalizedProduct, details: dict[str, dict[str, Any]]) -> float | None:
    """The seller's rating, known only for products whose page was already read."""
    page = details.get(p.offer_id)
    store = find_store({"seller_name": p.seller_name}, page) if page else None
    return round(store["rating"] * 20, 2) if store and store.get("rating") is not None else None


def rank_by_smart_value(
    ranked: list[ScoredProduct], request: CustomerRequest, preferences: dict[str, Any],
    details: dict[str, dict[str, Any]] | None = None,
) -> list[ScoredProduct]:
    if not ranked:
        return ranked
    weights = smart_weights(preferences)
    values: list[dict[str, float | None]] = []
    for item in ranked:
        known = set(weights) | {"performance", "warranty"}
        known -= set(item.unknown_criteria)
        quality = [getattr(item.breakdown, f"{c}_score") for c in ("performance", "warranty") if c in known]
        values.append({
            "match": _match(item.product, request, preferences),
            "quality": sum(quality) / len(quality) if quality else None,
            "price": item.breakdown.price_score,
            "trust": _trust(item.product, details or {}),
            "reviews": item.breakdown.reviews_score if "reviews" in known else None,
        })
    usable = [c for c in weights if any(v[c] is not None for v in values)]
    usable_weight = sum(weights[c] for c in usable)
    for item, value in zip(ranked, values):
        total = sum(weights[c] * (MISSING_DATA_SCORE if value[c] is None else value[c]) for c in usable)
        item.total_score = round(total / usable_weight, 2) if usable_weight else 0.0
        item.smart = SmartValue(weights=weights, scores=value)
        item.positioning = None
    ranked = sorted(ranked, key=lambda s: -s.total_score)
    for rank, item in enumerate(ranked, start=1):
        item.rank = rank
    ranked[0].positioning = "Best overall value"
    UtilityAgent()._assign_positioning(ranked)
    return ranked
