"""Tool of the price agent."""

from datetime import datetime, timezone

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import product_page, report
from qavyn.application.dto.shopping_context import ShoppingContext, UnknownProduct
from qavyn.domain.services.price_service import analyze_prices
from qavyn.domain.services.trust_service import find_store


def price_tool(context: ShoppingContext) -> Tool:
    @tool
    def analyze_price() -> str:
        """
        Analyze the recorded prices of one product; checks the current price only when asked to.

        Reads the rank the person refers to and the recorded prices from the shared context, and
        stores the analysis there. Checking the current price costs one search request.
        Returns a JSON report with the number of recorded observations.
        """
        try:
            product = context.product(context.ranks[0] if context.ranks else 0)
        except UnknownProduct as exc:
            return report(context, "price_agent", status="error", error_code="bad_rank", summary=str(exc))
        gone = False
        if context.refresh_price:
            product, page, failure = product_page(context, "price_agent", refresh=True)
            if failure:
                return failure
            store = find_store(product, page)
            gone = store is None
            if store:
                now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                context.price_history.append({"date": now, "price": store["price"], "seller": product.get("seller_name")})
        context.prices = analyze_prices(product["offer_id"], context.price_history, context.price_target)
        context.prices.seller, context.prices.seller_gone = product.get("seller_name"), gone
        return report(
            context, "price_agent", status="ok" if context.price_history else "empty",
            summary=f"{context.prices.observations} observations", data={"observations": context.prices.observations},
        )

    return analyze_price
