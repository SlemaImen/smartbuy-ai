"""Tool of the search agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.search_products import find_products


def search_tool(context: ShoppingContext) -> Tool:
    @tool
    def search_offers() -> str:
        """
        Search live offers for the structured request, then normalize and deduplicate them.

        Reads the request from the shared context and stores the offers found there.
        Returns a JSON report with the number of offers, how many lack data, and the search status.
        """
        outcome = find_products(context.effective_request)
        context.search_status, context.search_notice = outcome.status, outcome.notice
        context.found = outcome.products
        incomplete = sum(bool(p.missing_fields) for p in outcome.products)
        return report(
            context, "search_agent", status="ok" if outcome.products else "empty",
            summary=outcome.notice or f"{len(outcome.products)} offers, {incomplete} with missing data",
            data={"found": len(outcome.products), "incomplete": incomplete, "search_status": outcome.status},
        )

    return search_offers
