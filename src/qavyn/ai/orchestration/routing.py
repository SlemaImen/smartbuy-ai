"""Where the workflow goes next, decided from its state."""

import logging

from langgraph.types import Send

from qavyn.ai.orchestration.state import WorkflowState, load
from qavyn.application.dto.agent_result import AgentName
from qavyn.application.services.relaxation import propose
from qavyn.application.services.search_strategy import broaden

logger = logging.getLogger(__name__)


def _is_useless(name: AgentName, state: WorkflowState) -> bool:
    context = state["context"]
    return "search_agent" in state["ran"] and (
        (name == "filtering_agent" and not context["found"])
        or (name == "evaluation_agent" and not context["accepted"])
        or (name == "comparison_agent" and len(context["ranked"]) < 2)
    )


def next_agent(state: WorkflowState) -> str:
    """The first agent of the plan that still has something to work on."""
    if state.get("error"):
        return "finish"
    for name in state["todo"]:
        if not _is_useless(name, state):
            return "prepare_search" if name == "search_agent" else name
        logger.info("%s skipped: nothing to work on", name)
    return "finish"


def after_checkout(state: WorkflowState) -> str:
    checkout = state["context"]["checkout"]
    if state["error"] or not checkout or any(c["status"] == "blocked" for c in checkout["checks"]):
        return "finish"
    return "authorize_purchase"


def after_filtering(state: WorkflowState) -> str:
    """Every offer was excluded: see with the person whether a criterion can move."""
    if state["error"] or state["relaxed"] or state["context"]["accepted"] or not state["context"]["conversational"]:
        return next_agent(state)
    context = load(state)
    return "relax" if propose(context.rejected, context.effective_request) else next_agent(state)


def fan_out(state: WorkflowState) -> list[Send]:
    return [
        Send("search_agent", {"context": state["context"], "task": task, "attempt": state["attempt"]})
        for task in state["searches"]
    ]


def after_search(state: WorkflowState) -> str:
    context = state["context"]
    if not state["error"] and not context["found"]:
        if context["search_status"] == "error" and context["conversational"]:
            return "search_failed"
        if context["search_status"] == "no_results" and not state["broadened"] \
                and broaden(load(state).effective_request):
            return "broaden"
    return next_agent(state)
