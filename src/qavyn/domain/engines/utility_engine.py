"""Utility engine: score and rank eligible products. Demo version: a plain weighted average."""

from qavyn.config.core import private_core
from qavyn.domain.entities.product import FilterResult, NormalizedProduct, ScoreBreakdown, ScoredProduct
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

CRITERIA = ("price", "performance", "reviews", "battery", "warranty")


def _price(product: NormalizedProduct) -> float:
    return product.total_price if product.total_price is not None else product.price


def _share(value: float | None, values: list[float | None]) -> float | None:
    """The value as a percentage of the best one."""
    best = max((v for v in values if v is not None), default=0)
    return None if value is None else round(100 * value / best, 2) if best else 0.0


class UtilityAgent:
    """Weighted average of the criteria documented in this search. A missing value counts as zero."""

    def rank(self, accepted: list[FilterResult], request: CustomerRequest) -> list[ScoredProduct]:
        products = [result.product for result in accepted]
        scored = [self._score(product, products) for product in products]
        weights = {name: getattr(request.preferences, f"priority_{name}") for name in CRITERIA}
        documented = [name for name in CRITERIA if any(name not in item.unknown_criteria for item in scored)]
        weight = sum(weights[name] for name in documented)
        for item in scored:
            total = sum(weights[name] * getattr(item.breakdown, f"{name}_score") for name in documented)
            item.total_score = round(total / weight, 2) if weight else 0.0
        scored.sort(key=lambda item: item.total_score, reverse=True)
        for rank, item in enumerate(scored, start=1):
            item.rank = rank
        if scored:
            scored[0].positioning = "Best overall value"
        self._assign_positioning(scored)
        return scored

    @staticmethod
    def _score(product: NormalizedProduct, products: list[NormalizedProduct]) -> ScoredProduct:
        price = _price(product)
        scores = {
            "price": round(100 * min(map(_price, products)) / price, 2) if price else 100.0,
            "performance": _share(product.ram_gb, [p.ram_gb for p in products]),
            "reviews": None if product.review_score is None else round(min(product.review_score * 20, 100), 2),
            "battery": _share(product.battery_hours, [p.battery_hours for p in products]),
            "warranty": _share(product.warranty_months, [p.warranty_months for p in products]),
        }
        known = {name: score for name, score in scores.items() if score is not None}
        return ScoredProduct(
            product=product,
            breakdown=ScoreBreakdown(**{f"{name}_score": score for name, score in known.items()}),
            unknown_criteria=[name for name in scores if name not in known],
        )

    @staticmethod
    def _assign_positioning(scored: list[ScoredProduct]) -> None:
        if len(scored) < 2:
            return
        cheapest = min(scored, key=lambda item: _price(item.product))
        if cheapest.rank != 1:
            cheapest.positioning = "Budget option"
        strongest = max(scored, key=lambda item: item.breakdown.performance_score)
        if strongest.rank != 1 and strongest is not cheapest:
            strongest.positioning = "Best performance"


globals().update(private_core("utility_engine"))
