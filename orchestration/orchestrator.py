"""Orchestrator Agent: plans the work, delegates to the specialized agents, checks and assembles.

It is a SmolAgents `ToolCallingAgent` whose `managed_agents` are the specialists. The plan comes
from one model call (or from keywords); its execution is then driven by a PolicyModel, so each
delegation is a regular SmolAgents call without costing another model call.
"""

import logging
import time
from typing import Any

from smolagents import AgentError, LogLevel, Tool, ToolCallingAgent, tool

from agents import (
    create_comparison_agent, create_evaluation_agent, create_filtering_agent, create_preference_agent,
    create_recommendation_agent, create_research_agent, create_search_agent,
)
from agents.base import PolicyModel
from agents.recommendation_agent import write_template
from config.translations import t
from models.agent_contracts import AgentName, AgentReport, OrchestrationPlan, ShoppingResponse
from models.shopping_context import ShoppingContext
from orchestration.planning import LLMPlanner, keyword_plan
from services.request_preferences import apply_preferences
from tools.memory_store import MemoryStore

logger = logging.getLogger(__name__)

MAX_STEPS = 12
MAX_NOTES = 10
STEPS = {
    "preference_agent": "analyze", "search_agent": "search", "filtering_agent": "filter",
    "evaluation_agent": "scoring", "comparison_agent": "compare", "research_agent": "details",
    "recommendation_agent": "recommend",
}
TASKS = {
    "preference_agent": "Extract the purchase criteria from the message.",
    "search_agent": "Search live offers for the structured request.",
    "filtering_agent": "Remove the offers that break a mandatory criterion.",
    "evaluation_agent": "Score and rank the eligible offers.",
    "comparison_agent": "Compare the requested products.",
    "research_agent": "Fetch the details of the requested product.",
    "recommendation_agent": "Present and explain the recommendations.",
}


def _memory_tools(store: MemoryStore, context: ShoppingContext) -> list[Tool]:
    @tool
    def save_favorite(rank: int) -> str:
        """Save one product of the current results to the favorites.

        Args:
            rank: Rank of the product.
        """
        store.add_favorite(context.product(rank))
        return "Saved."

    @tool
    def remember_preference(preferences: dict) -> str:
        """Remember a delivery country or a short note for future conversations.

        Args:
            preferences: Values to store, with the keys 'country' and 'note'.
        """
        updates: dict[str, Any] = {}
        if preferences.get("country"):
            updates["country"] = preferences["country"]
        if preferences.get("note"):
            notes = store.preferences().get("notes", [])
            updates["notes"] = [*notes, preferences["note"][:200]][-MAX_NOTES:]
        store.set_preferences(updates)
        context.preferences = store.preferences()
        return "Remembered."

    return [save_favorite, remember_preference]


class OrchestratorAgent(ToolCallingAgent):
    """Central decision-maker. Use `handle()`; a given plan skips the planning step."""

    def __init__(
        self, context: ShoppingContext, plan: OrchestrationPlan | None = None, store: MemoryStore | None = None
    ):
        self.context = context
        self.plan = plan
        self.error_code: str | None = None
        self._pending: list[tuple[str, dict[str, Any]]] | None = None
        self._called: AgentName | None = None
        self._started = 0.0
        self.agents_run: list[AgentName] = []
        super().__init__(
            tools=_memory_tools(store, context) if store else [],
            managed_agents=[
                create_preference_agent(context), create_search_agent(context),
                create_filtering_agent(context), create_evaluation_agent(context),
                create_comparison_agent(context), create_research_agent(context),
                create_recommendation_agent(context),
            ],
            model=PolicyModel(self._next_action),
            max_steps=MAX_STEPS, verbosity_level=LogLevel.OFF,
        )

    def handle(self) -> ShoppingResponse:
        """Run the workflow and return a structured response. Never raises for an agent failure."""
        try:
            self.run(self.context.query)
        except AgentError as exc:
            logger.exception("Orchestration failed: %s", type(exc).__name__)
            self.error_code = "agent_error"
        return self._response()

    # ── Delegation ──────────────────────────────────────────────────────

    def _next_action(self) -> tuple[str, dict[str, Any]]:
        if self._pending is None:
            self._pending = self._actions(self._make_plan())
        elif self._called:
            self._check_report(self._called)
        self._called = None

        while self._pending:
            name, arguments = self._pending.pop(0)
            if name not in self.managed_agents:
                return name, arguments
            if self._is_useless(name):
                logger.info("%s skipped: nothing to work on", name)
                continue
            if name == "search_agent":
                self.context.effective_request = apply_preferences(self.context.request, self.context.preferences)
            self._called = name
            self._started = time.perf_counter()
            self.agents_run.append(name)
            self.context.on_step(STEPS[name])
            return name, arguments
        return "final_answer", {"answer": "done"}

    def _make_plan(self) -> OrchestrationPlan:
        context = self.context
        if self.plan is None:
            context.on_step("thinking")
            self.plan = LLMPlanner(context).plan()
            if self.plan is None and context.llm_failure == "refusal":
                context.llm_failure = None
                self.plan = OrchestrationPlan(agents=[], answer=t("chat_refusal", context.lang))
            if self.plan is None:
                self.plan = keyword_plan(context)
        context.ranks = self.plan.ranks
        logger.info("Plan: %s", ", ".join(self.plan.agents) or ("question" if self.plan.question else "direct answer"))
        return self.plan

    def _actions(self, plan: OrchestrationPlan) -> list[tuple[str, dict[str, Any]]]:
        actions: list[tuple[str, dict[str, Any]]] = []
        remembered = {k: v for k, v in (("country", plan.delivery_country), ("note", plan.note)) if v}
        if remembered and "remember_preference" in self.tools:
            actions.append(("remember_preference", {"preferences": remembered}))
        delegations = [(name, {"task": TASKS[name]}) for name in plan.agents]
        if plan.favorite_rank and "save_favorite" in self.tools:
            favorite = ("save_favorite", {"rank": plan.favorite_rank})
            # The rank designates a product on screen, or else one the search is about to find.
            on_screen = any(p["rank"] == plan.favorite_rank for p in self.context.products)
            return [*actions, favorite, *delegations] if on_screen else [*actions, *delegations, favorite]
        return [*actions, *delegations]

    def _is_useless(self, name: str) -> bool:
        context = self.context
        searching = "search_agent" in self.agents_run
        return searching and (
            (name == "filtering_agent" and not context.found)
            or (name == "evaluation_agent" and not context.accepted)
            or (name == "comparison_agent" and len(context.ranked) < 2)
        )

    def _check_report(self, name: AgentName) -> None:
        """Validate what an agent returned; stop delegating when the next agents could not work."""
        report = self.context.last_report(name)
        if report is None:
            report = AgentReport(agent=name, status="error", error_code="agent_error", summary="No report")
        logger.info(
            "%s: status=%s fallback=%s duration=%.2fs", name, report.status, report.used_fallback,
            time.perf_counter() - self._started,
        )
        if report.status != "error":
            return
        if name == "comparison_agent" and self.context.ranked:
            return  # A failed comparison does not invalidate the ranking.
        self.error_code = report.error_code or "agent_error"
        self._pending = []

    # ── Result ──────────────────────────────────────────────────────────

    def _response(self) -> ShoppingResponse:
        context, plan = self.context, self.plan or OrchestrationPlan(agents=[])
        text, options = "", []
        if self.error_code:
            text = t(self.error_code if self.error_code == "details_unavailable" else f"chat_{self.error_code}",
                     context.lang)
        elif plan.question:
            text, options = plan.question, plan.options
        elif plan.agents and context.conversational:
            if not context.advice:
                write_template(context)
            text = context.advice
        elif context.conversational:
            text = plan.answer or t("chat_done", context.lang)
        return ShoppingResponse(
            text=text, options=options, awaiting_answer=bool(plan.question), result=context.result, comparison=context.compared,
            details_for=context.details_for, agents=self.agents_run, error_code=self.error_code,
            offline_reason=context.llm_failure,
        )
