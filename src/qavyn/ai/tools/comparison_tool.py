"""Tool of the comparison agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.recommend_products import RecommendationBuilder
from qavyn.domain.services.comparison_service import MAX_COMPARED, compare

DEFAULT_COMPARED = 3


def comparison_tool(context: ShoppingContext) -> Tool:
    @tool
    def compare_offers() -> str:
        """
        Compare the requested products, or the three best ones when none is named.

        Reads the ranks the person refers to and the products on screen from the shared context,
        and stores the comparison there.
        Returns a JSON report with the comparison, or the error code "bad_rank".
        """
        products = (
            [RecommendationBuilder().describe(item) for item in context.ranked]
            if context.ranked else context.products
        )
        ranks = list(dict.fromkeys(context.ranks)) or [p["rank"] for p in products[:DEFAULT_COMPARED]]
        try:
            chosen = [context.product(rank, products) for rank in ranks][:MAX_COMPARED]
            context.comparison = compare(chosen)
        except ValueError as exc:  # includes UnknownProduct
            return report(context, "comparison_agent", status="error", error_code="bad_rank", summary=str(exc))
        context.compared = chosen
        return report(
            context, "comparison_agent", summary=f"{len(chosen)} products compared",
            data=context.comparison.model_dump(),
        )

    return compare_offers
