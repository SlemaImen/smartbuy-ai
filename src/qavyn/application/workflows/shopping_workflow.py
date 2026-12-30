"""Entry points without conversation: the search page, the command line and the tests."""

import logging
from typing import Any, Callable

from qavyn.ai.orchestration.orchestrator import Orchestrator
from qavyn.ai.orchestration.planning import SEARCH_CHAIN
from qavyn.application.dto.agent_result import AgentEvent, AgentName, OrchestrationPlan, ShoppingResponse
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.preference_service import apply_preferences
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore

__all__ = ["analyze_product", "apply_preferences", "run_pipeline", "understand_request"]

logger = logging.getLogger(__name__)

STEPS = {
    "orchestrator": "thinking", "preference_agent": "analyze", "search_agent": "search",
    "filtering_agent": "filter", "evaluation_agent": "scoring", "comparison_agent": "compare",
    "research_agent": "details", "trust_agent": "details", "price_agent": "details",
    "checkout_agent": "details", "order_agent": "details", "recommendation_agent": "recommend",
}


def _steps(on_step: Callable[[str], None] | None) -> Callable[[AgentEvent], None] | None:
    """Reduce the agents' events to one progress step each, even when searches run in parallel."""
    if on_step is None:
        return None
    last: list[str] = [""]

    def on_event(event: AgentEvent) -> None:
        step = STEPS[event.agent]
        if event.state == "start" and step != last[0]:
            last[0] = step
            on_step(step)

    return on_event


def understand_request(
    raw_query: str, preferences: dict[str, Any] | None = None,
    on_step: Callable[[str], None] | None = None,
) -> CustomerRequest:
    """Turn a query into a structured request, using the preference agent only."""
    context = ShoppingContext(query=raw_query, preferences=preferences or {})
    _, context = Orchestrator(on_event=_steps(on_step)).start(
        context, OrchestrationPlan(agents=["preference_agent"])
    )
    return context.request or CustomerRequest(raw_query=raw_query)


def run_pipeline(
    raw_query: str,
    request: CustomerRequest | None = None,
    preferences: dict[str, Any] | None = None,
    on_step: Callable[[str], None] | None = None,
    on_event: Callable[[AgentEvent], None] | None = None,
) -> dict[str, Any]:
    """Search, filter, score and recommend. A structured request skips the preference agent."""
    context = ShoppingContext(query=raw_query, preferences=preferences or {}, request=request)
    agents: list[AgentName] = [n for n in SEARCH_CHAIN if n != "preference_agent" or request is None]
    response, context = Orchestrator(on_event=on_event or _steps(on_step)).start(context, OrchestrationPlan(agents=agents))
    result = response.result
    if result is None:
        logger.error("The search did not complete: %s", response.error_code)
        used = context.request or CustomerRequest(raw_query=raw_query)
        result = {
            "recommendations": [], "rejected": [], "total_found": 0, "total_eligible": 0,
            "request": used.model_dump(exclude_unset=True), "data_source": "none",
            "search_status": "error", "search_notice": None,
            "message": "The search could not be completed. Please try again.",
        }
    result["agents"] = response.agents
    result["remarks"] = [remark.model_dump() for remark in context.remarks]
    return result


def analyze_product(
    product: dict[str, Any], agent: AgentName, store: MemoryStore,
    details: dict[str, dict[str, Any]] | None = None, refresh: bool = False,
    on_event: Callable[[AgentEvent], None] | None = None,
) -> ShoppingResponse:
    """Run the trust or the price agent on one product, outside a conversation.

    `details` caches the product pages already paid for; `refresh` pays for a new price check.
    """
    details = {} if details is None else details
    context = ShoppingContext(
        query=product["name"], previous_result={"recommendations": [product]}, details_cache=details,
        preferences=store.preferences(), refresh_price=refresh,
    )
    # Not a conversation: a check that is interrupted must not be offered as one to resume.
    response, context = Orchestrator(store, on_event, save_progress=False).start(
        context, OrchestrationPlan(agents=[agent], ranks=[product["rank"]])
    )
    details.update(context.details_cache)
    return response
