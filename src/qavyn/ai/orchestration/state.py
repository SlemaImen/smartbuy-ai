"""What one conversation turn carries from step to step."""

import operator
from typing import Annotated, Any, TypedDict

from qavyn.application.dto.agent_result import AgentName, OrchestrationPlan
from qavyn.application.dto.shopping_context import ShoppingContext


class WorkflowState(TypedDict, total=False):
    """Saved after every step, so it only holds JSON data."""

    context: dict[str, Any]
    plan: dict[str, Any] | None
    todo: list[AgentName]
    ran: list[AgentName]
    error: str | None
    searches: list[dict[str, Any]]
    attempt: int
    broadened: bool
    relaxed: bool
    # Parallel searches add their results here; `attempt` tells which round they belong to.
    batches: Annotated[list[dict[str, Any]], operator.add]


def new_state(context: ShoppingContext, plan: OrchestrationPlan | None = None) -> WorkflowState:
    return {
        "context": context.dump(), "plan": plan and plan.model_dump(), "todo": [], "ran": [], "error": None,
        "searches": [], "broadened": False, "relaxed": False,
    }


def load(state: WorkflowState) -> ShoppingContext:
    return ShoppingContext.model_validate(state["context"])
