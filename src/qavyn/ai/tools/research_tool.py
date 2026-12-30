"""Tool of the research agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext, UnknownProduct
from qavyn.application.use_cases.research_product import ProductResearchAgent
from qavyn.infrastructure.external.serpapi.google_shopping import SerpApiError


def research_tool(context: ShoppingContext) -> Tool:
    @tool
    def fetch_details() -> str:
        """
        Fetch specs, reviews and other sellers of one product. Costs one search request.

        Reads the rank the person refers to from the shared context (the first product when none
        is named), and stores the details there.
        Returns a JSON report, or the error code "bad_rank" or "details_unavailable".
        """
        try:
            product = context.product(context.ranks[0] if context.ranks else 0)
            context.details = ProductResearchAgent(context.details_cache).research(product)
        except UnknownProduct as exc:
            return report(context, "research_agent", status="error", error_code="bad_rank", summary=str(exc))
        except SerpApiError as exc:
            return report(
                context, "research_agent", status="error", error_code="details_unavailable", summary=str(exc)
            )
        context.details_for = product
        return report(context, "research_agent", summary=f"Details of #{product['rank']}")

    return fetch_details
