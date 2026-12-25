"""Step 5 — Utility-Based Agent: score and rank eligible products."""

from models.customer_request import CustomerRequest
from models.product import NormalizedProduct, ScoredProduct, ScoreBreakdown, FilterResult

# A criterion nobody provides is ignored; one that only this product lacks counts as
# neutral, so an offer without data neither wins by default nor is sunk by it.
MISSING_DATA_SCORE = 50.0


class UtilityAgent:
    """Computes a utility score for each eligible product and ranks them."""

    def rank(
        self, accepted: list[FilterResult], request: CustomerRequest
    ) -> list[ScoredProduct]:
        weights = {
            "price": request.preferences.priority_price,
            "performance": request.preferences.priority_performance,
            "reviews": request.preferences.priority_reviews,
            "battery": request.preferences.priority_battery,
            "warranty": request.preferences.priority_warranty,
        }

        products = [r.product for r in accepted]
        if not products:
            return []

        known_by_product = [self._known_criteria(p) for p in products]
        usable = set().union(*known_by_product)
        usable_weight = sum(weights[c] for c in usable)

        scored: list[ScoredProduct] = []
        for product, known in zip(products, known_by_product):
            breakdown = self._compute_breakdown(product, products, request)
            total = sum(
                weights[c] * (getattr(breakdown, f"{c}_score") if c in known else MISSING_DATA_SCORE)
                for c in usable
            )
            scored.append(
                ScoredProduct(
                    product=product,
                    total_score=round(total / usable_weight, 2) if usable_weight else 0.0,
                    breakdown=breakdown,
                    unknown_criteria=[c for c in weights if c not in known],
                )
            )

        scored.sort(key=lambda s: s.total_score, reverse=True)
        for i, item in enumerate(scored, start=1):
            item.rank = i
        if scored:
            scored[0].positioning = "Best overall value"
        self._assign_positioning(scored)
        return scored

    @staticmethod
    def _known_criteria(p: NormalizedProduct) -> set[str]:
        known = {"price"}
        if p.ram_gb is not None or p.storage_gb is not None:
            known.add("performance")
        if p.review_score is not None:
            known.add("reviews")
        if p.battery_hours is not None:
            known.add("battery")
        if p.warranty_months is not None:
            known.add("warranty")
        return known

    def _compute_breakdown(
        self,
        product: NormalizedProduct,
        all_products: list[NormalizedProduct],
        request: CustomerRequest,
    ) -> ScoreBreakdown:
        return ScoreBreakdown(
            price_score=self._score_price(product, all_products, request),
            performance_score=self._score_performance(product, all_products),
            reviews_score=self._score_reviews(product),
            battery_score=self._score_battery(product, all_products),
            warranty_score=self._score_warranty(product, all_products),
        )

    def _score_price(
        self, p: NormalizedProduct, all_p: list[NormalizedProduct], req: CustomerRequest
    ) -> float:
        total = p.total_price if p.total_price is not None else p.price
        prices = [
            (x.total_price if x.total_price is not None else x.price) for x in all_p
        ]
        min_p, max_p = min(prices), max(prices)
        if max_p == min_p:
            return 100.0
        return round(100 * (1 - (total - min_p) / (max_p - min_p)), 2)

    def _score_performance(self, p: NormalizedProduct, all_p: list[NormalizedProduct]) -> float:
        if p.ram_gb is None and p.storage_gb is None:
            return 0.0
        ram = p.ram_gb or 0
        storage = p.storage_gb or 0
        perf = ram * 2 + storage * 0.1
        all_perfs = [(x.ram_gb or 0) * 2 + (x.storage_gb or 0) * 0.1 for x in all_p]
        min_v, max_v = min(all_perfs), max(all_perfs)
        if max_v == min_v:
            return 100.0
        return round(100 * (perf - min_v) / (max_v - min_v), 2)

    def _score_reviews(self, p: NormalizedProduct) -> float:
        if p.review_score is None:
            return 0.0
        base = min(p.review_score / 5.0 * 100, 100)
        if p.review_count and p.review_count < 10:
            base *= 0.7
        return round(base, 2)

    def _score_battery(self, p: NormalizedProduct, all_p: list[NormalizedProduct]) -> float:
        if p.battery_hours is None:
            return 0.0
        hours = [x.battery_hours for x in all_p if x.battery_hours is not None]
        if not hours:
            return 0.0
        min_h, max_h = min(hours), max(hours)
        if max_h == min_h:
            return 100.0
        return round(100 * (p.battery_hours - min_h) / (max_h - min_h), 2)

    def _score_warranty(self, p: NormalizedProduct, all_p: list[NormalizedProduct]) -> float:
        if p.warranty_months is None:
            return 0.0
        months = [x.warranty_months for x in all_p if x.warranty_months is not None]
        if not months:
            return 0.0
        min_m, max_m = min(months), max(months)
        if max_m == min_m:
            return 100.0
        return round(100 * (p.warranty_months - min_m) / (max_m - min_m), 2)

    def _assign_positioning(self, scored: list[ScoredProduct]) -> None:
        if len(scored) < 2:
            return
        cheapest = min(scored, key=lambda s: s.product.total_price or s.product.price)
        if cheapest.rank != 1:
            cheapest.positioning = "Budget option"
        best_perf = max(scored, key=lambda s: s.breakdown.performance_score)
        if best_perf.rank != 1 and best_perf != cheapest:
            best_perf.positioning = "Best performance"
