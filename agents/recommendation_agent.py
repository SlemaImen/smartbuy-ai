"""Step 7 — Recommendation Agent: turn the ranking into explained, displayable results."""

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
                "offer_id": p.offer_id,
                "rank": item.rank,
                "name": p.name,
                "brand": p.brand,
                "model": p.model,
                "total_price": p.total_price if p.total_price is not None else p.price,
                "currency": p.currency,
                "score": item.total_score,
                "goal_score": item.goal.goal_score,
                "positioning": item.positioning,
                "source": p.source,
                "seller_name": p.seller_name,
                "url": p.url,
                "image_url": p.image_url,
                "detail_token": p.detail_token,
                "condition": p.condition,
                "review_score": p.review_score,
                "review_count": p.review_count,
                "shipping_cost": p.shipping_cost,
                "specs": {
                    "ram_gb": p.ram_gb,
                    "storage_gb": p.storage_gb,
                    "storage_type": p.storage_type,
                    "cpu": p.cpu,
                    "battery_hours": p.battery_hours,
                },
                "unknown_criteria": item.unknown_criteria,
                "collected_at": p.collected_at.isoformat(),
                "breakdown": {
                    "price": item.breakdown.price_score,
                    "performance": item.breakdown.performance_score,
                    "reviews": item.breakdown.reviews_score,
                    "battery": item.breakdown.battery_score,
                    "warranty": item.breakdown.warranty_score,
                },
                "goal_detail": {
                    "meets_budget": item.goal.meets_budget,
                    "budget_penalty": item.goal.budget_penalty,
                    "meets_ram": item.goal.meets_ram,
                    "ram_penalty": item.goal.ram_penalty,
                    "meets_storage": item.goal.meets_storage,
                    "storage_penalty": item.goal.storage_penalty,
                    "total_penalty": item.goal.total_penalty,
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

        if not item.goal.meets_budget:
            parts.append(f"over budget (penalty: -{item.goal.budget_penalty:.0f})")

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
