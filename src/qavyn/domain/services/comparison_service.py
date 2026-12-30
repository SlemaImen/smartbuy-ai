"""Compare displayed products: strengths, weaknesses, price gap and value for money."""

from typing import Any

from qavyn.application.dto.agent_result import ComparisonReport, Highlights, ProductVerdict

MAX_COMPARED = 4
# Below this gap on a 0-100 criterion, two products are considered equivalent.
MEANINGFUL_GAP = 10.0
QUALITY_CRITERIA = ("performance", "reviews")


def value_score(product: dict[str, Any]) -> float | None:
    """Balance price and quality equally. None when nothing is known about quality."""
    known = [c for c in QUALITY_CRITERIA if c not in product["unknown_criteria"]]
    if not known:
        return None
    quality = sum(product["breakdown"][c] for c in known) / len(known)
    return (product["breakdown"]["price"] + quality) / 2


def best_value(products: list[dict[str, Any]]) -> int | None:
    """Rank of the best value for money, if at least two products can be judged."""
    scores = [(score, -p["rank"]) for p in products if (score := value_score(p)) is not None]
    return -max(scores)[1] if len(scores) >= 2 else None


def best_quality(products: list[dict[str, Any]]) -> int | None:
    """Rank of the best documented quality, if at least two products can be judged."""
    scores = []
    for p in products:
        known = [c for c in QUALITY_CRITERIA if c not in p["unknown_criteria"]]
        if known and (p.get("review_count") or 0) >= 10:
            scores.append((sum(p["breakdown"][c] for c in known) / len(known), -p["rank"]))
    return -max(scores)[1] if len(scores) >= 2 else None


def highlights(products: list[dict[str, Any]]) -> Highlights:
    if not products:
        return Highlights()
    cheapest = min(products, key=lambda p: p["total_price"])
    return Highlights(
        best_overall=min(p["rank"] for p in products),
        best_budget=cheapest["rank"] if len(products) > 1 else None,
        best_value=best_value(products),
        best_quality=best_quality(products),
    )


def compare(products: list[dict[str, Any]]) -> ComparisonReport:
    if len(products) < 2:
        raise ValueError("Pick at least two different products.")
    verdicts = [
        ProductVerdict(rank=p["rank"], name=p["name"], unknown=p["unknown_criteria"]) for p in products
    ]
    for criterion in products[0]["breakdown"]:
        known = {
            p["rank"]: p["breakdown"][criterion] for p in products if criterion not in p["unknown_criteria"]
        }
        if len(known) < 2 or max(known.values()) - min(known.values()) < MEANINGFUL_GAP:
            continue
        for verdict in verdicts:
            if known.get(verdict.rank) == max(known.values()):
                verdict.advantages.append(criterion)
            elif known.get(verdict.rank) == min(known.values()):
                verdict.disadvantages.append(criterion)
    prices = [p["total_price"] for p in products]
    return ComparisonReport(
        products=verdicts,
        cheapest_rank=min(products, key=lambda p: p["total_price"])["rank"],
        best_score_rank=max(products, key=lambda p: p["score"])["rank"],
        best_value_rank=best_value(products),
        price_gap=round(max(prices) - min(prices), 2),
    )
