"""Read the recorded prices of one offer. Only observations count: nothing is predicted or filled in."""

from datetime import datetime
from typing import Any

from qavyn.application.dto.agent_result import PriceAnalysis

# Below these, a price cannot honestly be called low or high.
MIN_OBSERVATIONS = 3
MIN_DAYS = 7
SAME = 0.02


def offer_price(product: dict[str, Any]) -> float:
    """Price without shipping, the only one comparable from one day to the next."""
    return round(product["total_price"] - (product.get("shipping_cost") or 0), 2)


def analyze_prices(offer_id: str, history: list[dict[str, Any]], target: float | None = None) -> PriceAnalysis:
    # Dates are UTC, with or without the offset: the first 19 characters are comparable.
    points = sorted(({**p, "date": p["date"][:19]} for p in history), key=lambda p: p["date"])
    if not points:
        return PriceAnalysis(offer_id=offer_id, target=target)
    prices = [p["price"] for p in points]
    current, lowest, highest = prices[-1], min(prices), max(prices)
    days = (datetime.fromisoformat(points[-1]["date"]) - datetime.fromisoformat(points[0]["date"])).days
    verdict = "insufficient"
    if len(points) >= MIN_OBSERVATIONS and days >= MIN_DAYS:
        if highest - lowest <= SAME * highest:
            verdict = "stable"
        elif current <= lowest * (1 + SAME):
            verdict = "lowest"
        elif current >= highest * (1 - SAME):
            verdict = "highest"
        else:
            verdict = "between"
    return PriceAnalysis(
        offer_id=offer_id, current=current, first=prices[0], lowest=lowest, highest=highest,
        change=round(current - prices[0], 2), observations=len(points), days=days, verdict=verdict,
        last_seen=points[-1]["date"], target=target, target_reached=target is not None and current <= target,
    )
