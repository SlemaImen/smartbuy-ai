"""Tool of the trust agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import product_page, report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.domain.services.trust_service import assess_trust


def trust_tool(context: ShoppingContext) -> Tool:
    @tool
    def check_seller() -> str:
        """
        Read the seller, reviews, warranty and returns of one product. Costs one search request.

        Reads the rank the person refers to from the shared context, and stores the trust
        assessment there.
        Returns a JSON report with the trust level and the number of signals and of unknowns.
        """
        product, page, failure = product_page(context, "trust_agent")
        if failure:
            return failure
        context.trust = assess_trust(product, page)
        return report(
            context, "trust_agent", summary=f"{len(context.trust.signals)} signals, {len(context.trust.missing)} unknown",
            data={"level": context.trust.level, "signals": len(context.trust.signals), "missing": len(context.trust.missing)},
        )

    return check_seller
