"""Tool of the evaluation agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.domain.engines.ranking_engine import evaluate
from qavyn.domain.engines.smart_value import rank_by_smart_value


def evaluation_tool(context: ShoppingContext) -> Tool:
    @tool
    def score_offers() -> str:
        """
        Score the eligible offers on the user's criteria and rank them.

        Reads the eligible offers, the request and the preferred score model from the shared
        context, and stores the ranking there.
        Returns a JSON report with the number of offers ranked and the best score.
        """
        context.ranked = evaluate(context.accepted, context.effective_request)
        if context.preferences.get("score_model") == "smart":
            context.ranked = rank_by_smart_value(
                context.ranked, context.effective_request, context.preferences, context.details_cache
            )
        best = context.ranked[0]
        return report(
            context, "evaluation_agent", summary=f"{len(context.ranked)} offers ranked",
            data={"ranked": len(context.ranked), "best_score": best.total_score},
        )

    return score_offers
