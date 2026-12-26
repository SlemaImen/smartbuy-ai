"""Tools of the checkout and order agents. None of them can authorize or execute a purchase."""

from smolagents import Tool, tool

from checkout.checkout_manager import CheckoutManager
from checkout.order_manager import OrderManager
from models.shopping_context import ShoppingContext
from security.purchase_policy import PurchaseRefused
from tools.purchase_store import PurchaseStore
from tools.shopping_tools import _report

ORDERS_SHOWN = 10


def checkout_tool(context: ShoppingContext, manager: CheckoutManager | None) -> Tool:
    @tool
    def prepare_checkout() -> str:
        """Verify price, stock, shipping, address and spending limits, and prepare the purchase. Buys nothing."""
        if context.purchase is None:
            return _report(context, "checkout_agent", status="error", error_code="nothing_to_buy", summary="No request")
        checkouts = manager or CheckoutManager(PurchaseStore(), context.preferences)
        try:
            context.checkout = checkouts.prepare(context.purchase)
        except PurchaseRefused as exc:
            return _report(context, "checkout_agent", status="error", error_code=exc.reason, summary=exc.reason)
        checks = context.checkout.checks
        return _report(
            context, "checkout_agent", summary=f"{len(checks)} checks",
            data={"checks": len(checks), "alerts": sum(c.status != "ok" for c in checks), "blocked": context.checkout.blocked},
        )

    return prepare_checkout


def order_tool(context: ShoppingContext, manager: OrderManager | None) -> Tool:
    @tool
    def follow_orders() -> str:
        """Get the reference and status of the order just made, or list the latest orders."""
        orders = manager or OrderManager(PurchaseStore())
        if context.order:
            try:
                context.order = orders.refresh(context.order)
            except PurchaseRefused as exc:
                # The purchase itself is not in question: only its news are missing.
                return _report(context, "order_agent", summary=exc.reason, data={"status": context.order.status, "count": 1})
            return _report(
                context, "order_agent", summary=context.order.status, data={"status": context.order.status, "count": 1},
            )
        context.orders = orders.orders()[:ORDERS_SHOWN]
        return _report(
            context, "order_agent", status="ok" if context.orders else "empty",
            summary=f"{len(context.orders)} orders", data={"count": len(context.orders)},
        )

    return follow_orders
