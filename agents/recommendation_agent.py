"""Step 6 — Recommendation Agent: explain the ranking to the user.

Uses an LLM to produce rich, personalized explanations when available;
falls back to template-based reasons otherwise.
"""

import logging

from models.product import ScoredProduct, FilterResult
from tools.llm_client import chat_completion

logger = logging.getLogger(__name__)

RECOMMENDATION_PROMPT = """\
You are a shopping advisor. Given a ranked list of products with their scores,
write a brief, helpful recommendation summary in 2-3 sentences per product.

For each product, mention:
- Why it ranked where it did (what scores are strong/weak)
- Its goal compliance (did it meet the budget and spec goals?)
- Who this product is best suited for

Be concise and practical. Write in the same language as the user's query.
Do NOT use markdown. Return one paragraph per product, separated by "---"."""


class RecommendationAgent:
    """Generates human-readable explanations for the ranked results."""

    def explain(
        self,
        ranked: list[ScoredProduct],
        rejected: list[FilterResult],
        raw_query: str = "",
    ) -> dict:
        llm_explanations = self._try_llm_explanations(ranked, raw_query)

        recommendations = []
        for i, item in enumerate(ranked):
            p = item.product
            rec = {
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
                "why": (
                    llm_explanations[i]
                    if llm_explanations and i < len(llm_explanations)
                    else self._build_reason(item)
                ),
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

    def _try_llm_explanations(
        self, ranked: list[ScoredProduct], raw_query: str
    ) -> list[str] | None:
        if not ranked or not raw_query:
            return None

        product_summaries = []
        for item in ranked:
            p = item.product
            price = p.total_price if p.total_price is not None else p.price
            summary = (
                f"#{item.rank} {p.name} — {price:.0f} EUR, "
                f"score={item.total_score:.1f}/100, "
                f"goal={item.goal.goal_score:.0f}/100 "
                f"(budget {'OK' if item.goal.meets_budget else 'OVER'}), "
                f"price={item.breakdown.price_score:.0f}, "
                f"perf={item.breakdown.performance_score:.0f}, "
                f"reviews={item.breakdown.reviews_score:.0f}"
            )
            product_summaries.append(summary)

        user_msg = (
            f"User query: {raw_query}\n\n"
            f"Ranked products:\n" + "\n".join(product_summaries)
        )

        response = chat_completion(RECOMMENDATION_PROMPT, user_msg, max_tokens=1500)
        if response is None:
            return None

        explanations = [part.strip() for part in response.split("---") if part.strip()]
        logger.info("LLM generated %d recommendation explanations.", len(explanations))
        return explanations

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
