"""Tool of the recommendation agent, and the displayable result it builds."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.recommend_products import RecommendationBuilder
from qavyn.domain.services.comparison_service import highlights


def build_result(context: ShoppingContext) -> None:
    """Assemble the displayable result of a new search, with the notable products marked."""
    result = RecommendationBuilder().explain(context.ranked, context.rejected)
    products = result["recommendations"]
    notable = highlights(products)
    for product in products:
        if product["rank"] == notable.best_value and not product["positioning"]:
            product["positioning"] = "Best value for money"
    result["highlights"] = notable.model_dump()
    result["request"] = context.request.model_dump(exclude_unset=True)
    result["data_source"] = "google_shopping" if context.found else "none"
    result["search_status"] = context.search_status
    result["search_notice"] = context.search_notice
    if not products:
        result["message"] = (
            context.search_notice
            or "No products match your requirements. Consider adjusting your budget or constraints."
        )
    if context.remarks:
        result["remarks"] = [remark.model_dump() for remark in context.remarks]
    context.result = result


def recommendation_tool(context: ShoppingContext) -> Tool:
    @tool
    def build_recommendations() -> str:
        """
        Turn the ranking into explained recommendations and mark the notable products.

        Reads the ranking and the excluded offers from the shared context, and stores the
        displayable result there.
        Returns a JSON report with the ranks of the notable products.
        """
        build_result(context)
        products = context.result["recommendations"]
        return report(
            context, "recommendation_agent", status="ok" if products else "empty",
            summary=f"{len(products)} recommendations", data=context.result["highlights"],
        )

    return build_recommendations
