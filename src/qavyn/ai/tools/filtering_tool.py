"""Tool of the filtering agent."""

from smolagents import Tool, tool

from qavyn.ai.tools.reporting import report
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.config.stores import sold_by
from qavyn.domain.engines.eligibility_engine import RuleBasedAgent
from qavyn.domain.entities.product import FilterResult


def _apply_stores(context: ShoppingContext) -> None:
    """The rule engine knows nothing about shops: exclude the other sellers here."""
    stores = context.effective_request.stores
    if not stores:
        return
    accepted: list[FilterResult] = []
    for item in [*context.accepted, *context.rejected]:
        if not sold_by(item.product.seller_name, stores):
            item.rejection_reasons.append(
                f"Seller mismatch: {item.product.seller_name or '?'} != {', '.join(stores)}"
            )
            if item.eligible:
                context.rejected.append(item)
            item.eligible = False
        elif item.eligible:
            accepted.append(item)
    context.accepted = accepted


def filtering_tool(context: ShoppingContext) -> Tool:
    @tool
    def filter_offers() -> str:
        """
        Remove the offers that break a mandatory criterion and record why.

        Reads the offers found and the request from the shared context, and stores the eligible
        and the excluded offers there.
        Returns a JSON report with both counts and the number of exclusions per reason.
        """
        context.accepted, context.rejected = RuleBasedAgent().filter_all(context.found, context.effective_request)
        _apply_stores(context)
        reasons: dict[str, int] = {}
        for item in context.rejected:
            for reason in item.rejection_reasons:
                kind = reason.split(":")[0]
                reasons[kind] = reasons.get(kind, 0) + 1
        return report(
            context, "filtering_agent", status="ok" if context.accepted else "empty",
            summary=f"{len(context.accepted)} eligible, {len(context.rejected)} excluded",
            data={"eligible": len(context.accepted), "excluded": len(context.rejected), "reasons": reasons},
        )

    return filter_offers
