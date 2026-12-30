"""What is known about a seller and a product's reviews.

Facts are copied from the source. Signals are our own reading of them, by fixed rules: they never
say that an offer is a fraud, and everything the source does not give is listed as missing.
"""

import re
from datetime import datetime, timezone
from statistics import median
from typing import Any

from qavyn.application.dto.agent_result import TrustAssessment, TrustSignal

_FACTS = {
    "availability": r"stock|voorraad|auf lager|lieferbar|rupture|épuisé|uitverkocht|vorrätig",
    "delivery": r"livraison|delivery|bezorg|levering|lieferung|versand",
    "returns": r"retour|return|rückgabe",
    "warranty": r"garantie|warranty",
}
WELL_RATED, POORLY_RATED = 4.0, 3.5
ENOUGH_SELLER_REVIEWS, FEW_REVIEWS, MANY_REVIEWS = 100, 10, 50
SPLIT_SHARE = 0.2
# Share of the median price of the other sellers below which a price deserves a check.
LOW_PRICE = 0.6


def _key(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def find_store(product: dict[str, Any], details: dict[str, Any]) -> dict[str, Any] | None:
    """The seller of this offer on the product page."""
    wanted = _key(product.get("seller_name"))
    if not wanted:
        return None
    stores = details.get("stores", [])
    return next((s for s in stores if _key(s["name"]) == wanted), None) or next(
        (s for s in stores if len(_key(s["name"])) > 3 and (_key(s["name"]) in wanted or wanted in _key(s["name"]))), None
    )


def seller_facts(product: dict[str, Any], details: dict[str, Any]) -> dict[str, str]:
    """Stock, delivery, returns and warranty, in the words of the source."""
    store = find_store(product, details) or {}
    facts = {}
    for name, pattern in _FACTS.items():
        text = next((o for o in store.get("offers", []) if re.search(pattern, o, re.I)), None)
        if text is None and name == "warranty":
            text = next(
                (f["value"] for f in details.get("features", []) if re.search(pattern, f["title"], re.I)), None
            )
        if text:
            facts[name] = text
    return facts


def is_in_stock(product: dict[str, Any], details: dict[str, Any] | None) -> bool:
    """Only when the source says so."""
    text = seller_facts(product, details).get("availability", "") if details else ""
    return bool(text) and not re.search(r"rupture|épuisé|uitverkocht|out of stock|nicht|niet|hors stock", text, re.I)


def _signals(assessment: TrustAssessment, price: float, others: list[float]) -> list[TrustSignal]:
    found: list[TrustSignal] = []

    def add(key: str, level: str, **values: Any) -> None:
        found.append(TrustSignal(key=key, level=level, values=values))

    rating, count = assessment.seller_rating, assessment.seller_reviews or 0
    if rating is not None:
        if rating < POORLY_RATED:
            add("seller_low", "caution", rating=f"{rating:.1f}")
        elif rating >= WELL_RATED and count >= ENOUGH_SELLER_REVIEWS:
            add("seller_good", "good", rating=f"{rating:.1f}", n=count)
    if assessment.rating is not None:
        total = sum(assessment.rating_counts.values())
        unhappy = (assessment.rating_counts.get(1, 0) + assessment.rating_counts.get(2, 0)) / total if total else 0
        if (assessment.review_count or 0) < FEW_REVIEWS:
            add("reviews_few", "caution", n=assessment.review_count or 0)
        elif total >= FEW_REVIEWS and unhappy >= SPLIT_SHARE:
            add("reviews_split", "caution", share=f"{unhappy:.0%}")
        elif assessment.rating >= WELL_RATED and (assessment.review_count or 0) >= MANY_REVIEWS:
            add("reviews_good", "good", rating=f"{assessment.rating:.1f}", n=assessment.review_count)
    if len(others) >= 2 and price < LOW_PRICE * median(others):
        add("price_low", "caution", median=f"{median(others):.2f}")
    return found


def assess_trust(product: dict[str, Any], details: dict[str, Any]) -> TrustAssessment:
    store = find_store(product, details)
    price = product["total_price"] - (product.get("shipping_cost") or 0)
    others = [s["price"] for s in details.get("stores", []) if s is not store]
    assessment = TrustAssessment(
        offer_id=product["offer_id"], seller=product.get("seller_name"),
        seller_rating=(store or {}).get("rating"), seller_reviews=(store or {}).get("reviews"),
        facts=seller_facts(product, details), sellers=len(details.get("stores", [])),
        rating=details.get("rating"), review_count=details.get("review_count"),
        rating_counts=details.get("rating_counts") or {},
        checked_at=datetime.now(timezone.utc).isoformat(timespec="minutes"),
    )
    assessment.signals = _signals(assessment, price, others)
    assessment.missing = [name for name in _FACTS if name not in assessment.facts]
    if assessment.seller_rating is None:
        assessment.missing.insert(0, "seller_rating")
    if assessment.rating is None:
        assessment.missing.append("reviews")
    levels = [s.level for s in assessment.signals]
    if "caution" in levels:
        assessment.level = "caution"
    elif assessment.seller_rating is not None and levels.count("good") >= 2:
        assessment.level = "good"
    return assessment
