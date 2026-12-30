"""Tool of the order agent. It cannot change what was bought."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases.manage_orders import OrderManager
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore

ORDERS_SHOWN = 10


def order_tool(context: ShoppingContext, manager: OrderManager | None) -> Tool:
    @tool
    def follow_orders() -> str:
        """
        Get the reference and status of the order just made, or list the latest orders.

        Reads the order just made from the shared context, and stores the refreshed order or the
        latest orders there.
        Returns a JSON report with the status of the order, or the number of orders.
        """
        orders = manager or OrderManager(PurchaseStore())
        if context.order:
            try:
                context.order = orders.refresh(context.order)
            except PurchaseRefused as exc:
                # The purchase itself is not in question: only its news are missing.
                return report(context, "order_agent", summary=exc.reason, data={"status": context.order.status, "count": 1})
            return report(
                context, "order_agent", summary=context.order.status, data={"status": context.order.status, "count": 1},
            )
        context.orders = orders.orders()[:ORDERS_SHOWN]
        return report(
            context, "order_agent", status="ok" if context.orders else "empty",
            summary=f"{len(context.orders)} orders", data={"count": len(context.orders)},
        )

    return follow_orders
