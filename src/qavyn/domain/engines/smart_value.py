"""Optional ranking: requirement match, quality, total price, seller trust and reviews.

Demo version: equal default weights, and a plain average of what is documented.
"""

from typing import Any

from qavyn.config.core import private_core
from qavyn.config.stores import sold_by
from qavyn.domain.engines.utility_engine import UtilityAgent
from qavyn.domain.entities.product import NormalizedProduct, ScoredProduct, SmartValue
from qavyn.domain.services.trust_service import find_store
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

DEFAULT_SMART_WEIGHTS = {"match": 0.2, "quality": 0.2, "price": 0.2, "trust": 0.2, "reviews": 0.2}


def smart_weights(preferences: dict[str, Any]) -> dict[str, float]:
    weights = {name: float(preferences.get(f"sv_{name}", w)) for name, w in DEFAULT_SMART_WEIGHTS.items()}
    total = sum(weights.values())
    return {name: w / total for name, w in weights.items()} if total else dict(DEFAULT_SMART_WEIGHTS)


def _match(product: NormalizedProduct, request: CustomerRequest, preferences: dict[str, Any]) -> float | None:
    """Share of the brand and merchant wishes that the offer meets."""
    checks = []
    if brands := request.brands or preferences.get("brands"):
        checks.append(any(brand.lower() in product.name.lower() for brand in brands))
    if stores := request.stores or preferences.get("stores"):
        checks.append(bool(sold_by(product.seller_name, stores)))
    return round(100 * sum(checks) / len(checks), 2) if checks else None


def _trust(product: NormalizedProduct, details: dict[str, dict[str, Any]]) -> float | None:
    """The seller's rating, known only for products whose page was already read."""
    page = details.get(product.offer_id)
    store = find_store({"seller_name": product.seller_name}, page) if page else None
    return round(store["rating"] * 20, 2) if store and store.get("rating") is not None else None


def rank_by_smart_value(
    ranked: list[ScoredProduct], request: CustomerRequest, preferences: dict[str, Any],
    details: dict[str, dict[str, Any]] | None = None,
) -> list[ScoredProduct]:
    if not ranked:
        return ranked
    weights = smart_weights(preferences)
    for item in ranked:
        missing = item.unknown_criteria
        scores = {
            "match": _match(item.product, request, preferences),
            "quality": None if "performance" in missing else item.breakdown.performance_score,
            "price": item.breakdown.price_score,
            "trust": _trust(item.product, details or {}),
            "reviews": None if "reviews" in missing else item.breakdown.reviews_score,
        }
        known = {name: score for name, score in scores.items() if score is not None}
        weight = sum(weights[name] for name in known)
        total = sum(weights[name] * score for name, score in known.items())
        item.total_score = round(total / weight, 2) if weight else 0.0
        item.smart = SmartValue(weights=weights, scores=scores)
        item.positioning = None
    ranked = sorted(ranked, key=lambda item: -item.total_score)
    for rank, item in enumerate(ranked, start=1):
        item.rank = rank
    ranked[0].positioning = "Best overall value"
    UtilityAgent()._assign_positioning(ranked)
    return ranked


globals().update(private_core("smart_value"))
