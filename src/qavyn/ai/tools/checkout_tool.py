"""Tool of the checkout agent. It cannot authorize or execute a purchase."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.purchase_products import CheckoutManager
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore


def checkout_tool(context: ShoppingContext, manager: CheckoutManager | None) -> Tool:
    @tool
    def prepare_checkout() -> str:
        """
        Verify price, stock, shipping, address and spending limits, and prepare the purchase. Buys nothing.

        Reads the purchase request from the shared context, and stores the prepared checkout there.
        Returns a JSON report with the number of checks and of alerts, or the reason of the refusal.
        """
        if context.purchase is None:
            return report(context, "checkout_agent", status="error", error_code="nothing_to_buy", summary="No request")
        checkouts = manager or CheckoutManager(PurchaseStore(), context.preferences)
        try:
            context.checkout = checkouts.prepare(context.purchase)
        except PurchaseRefused as exc:
            return report(context, "checkout_agent", status="error", error_code=exc.reason, summary=exc.reason)
        checks = context.checkout.checks
        return report(
            context, "checkout_agent", summary=f"{len(checks)} checks",
            data={"checks": len(checks), "alerts": sum(c.status != "ok" for c in checks), "blocked": context.checkout.blocked},
        )

    return prepare_checkout
