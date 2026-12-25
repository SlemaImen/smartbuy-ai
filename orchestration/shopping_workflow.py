"""Entry points without conversation: the search page, the command line and the tests."""

import logging
from typing import Any, Callable

from models.agent_contracts import AgentEvent, AgentName, OrchestrationPlan
from models.customer_request import CustomerRequest
from models.shopping_context import ShoppingContext
from orchestration.orchestrator import Orchestrator
from orchestration.planning import SEARCH_CHAIN
from services.request_preferences import apply_preferences

__all__ = ["apply_preferences", "run_pipeline", "understand_request"]

logger = logging.getLogger(__name__)

STEPS = {
    "orchestrator": "thinking", "preference_agent": "analyze", "search_agent": "search",
    "filtering_agent": "filter", "evaluation_agent": "scoring", "comparison_agent": "compare",
    "research_agent": "details", "recommendation_agent": "recommend",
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
) -> dict[str, Any]:
    """Search, filter, score and recommend. A structured request skips the preference agent."""
    context = ShoppingContext(query=raw_query, preferences=preferences or {}, request=request)
    agents: list[AgentName] = [n for n in SEARCH_CHAIN if n != "preference_agent" or request is None]
    response, context = Orchestrator(on_event=_steps(on_step)).start(context, OrchestrationPlan(agents=agents))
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
    return result
