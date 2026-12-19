"""Step 6 — Recommendation Agent: explain the ranking to the user."""

from models.product import ScoredProduct, FilterResult


class RecommendationAgent:
    """Generates human-readable explanations for the ranked results."""

    def explain(
        self,
        ranked: list[ScoredProduct],
        rejected: list[FilterResult],
    ) -> dict:
        recommendations = []
        for item in ranked:
            p = item.product
            rec = {
                "rank": item.rank,
                "name": p.name,
                "brand": p.brand,
                "model": p.model,
                "total_price": p.total_price if p.total_price is not None else p.price,
                "currency": p.currency,
                "score": item.total_score,
                "positioning": item.positioning,
                "source": p.source,
                "seller_name": p.seller_name,
                "url": p.url,
                "breakdown": {
                    "price": item.breakdown.price_score,
                    "performance": item.breakdown.performance_score,
                    "reviews": item.breakdown.reviews_score,
                    "battery": item.breakdown.battery_score,
                    "warranty": item.breakdown.warranty_score,
                },
                "missing_data": p.missing_fields,
                "why": self._build_reason(item),
            }
            recommendations.append(rec)

        rejection_summary = []
        for r in rejected:
            rejection_summary.append({
                "name": r.product.name,
                "source": r.product.source,
                "seller_name": r.product.seller_name,
                "reasons": r.rejection_reasons,
            })

        return {
            "recommendations": recommendations,
            "rejected": rejection_summary,
            "total_found": len(ranked) + len(rejected),
            "total_eligible": len(ranked),
        }

    def _build_reason(self, item: ScoredProduct) -> str:
        parts = []
        b = item.breakdown
        scores = {
            "price": b.price_score,
            "performance": b.performance_score,
            "reviews": b.reviews_score,
            "battery": b.battery_score,
            "warranty": b.warranty_score,
        }
        top_criteria = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:2]
        for name, score in top_criteria:
            if score > 0:
                parts.append(f"strong {name} ({score:.0f}/100)")

        if item.product.missing_fields:
            parts.append(f"missing info: {', '.join(item.product.missing_fields)}")

        if item.positioning:
            return f"{item.positioning}. " + "; ".join(parts)
        return "; ".join(parts) if parts else "Balanced option"
