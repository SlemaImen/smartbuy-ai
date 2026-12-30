"""Conversation with the user: keeps its state and hands each message to the orchestrator."""

import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from qavyn.ai.orchestration.orchestrator import Orchestrator, Unfinished
from qavyn.application.dto.agent_result import AgentEvent, AgentReport, OrchestrationPlan, Pause, PriceAnalysis, ShoppingResponse, TrustAssessment
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.domain.entities.order import Order
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore

HISTORY_KEPT = 8


@dataclass
class ConversationState:
    messages: list[dict[str, str]] = field(default_factory=list)
    request: CustomerRequest | None = None
    result: dict[str, Any] | None = None
    # Turn saved by the workflow and not finished yet; `pause` says what it waits for.
    thread: str | None = None
    pause: Pause | None = None
    details: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Budget and country chosen for this conversation only; they win over the saved preferences.
    defaults: dict[str, Any] = field(default_factory=dict)

    @property
    def interrupted(self) -> bool:
        """The turn was stopped while the agents were working, and nobody waits for an answer."""
        return self.thread is not None and self.pause is None

    def load_result(self, result: dict[str, Any]) -> None:
        self.result = result
        self.request = CustomerRequest(**result["request"]) if result.get("request") else None


@dataclass
class Reply:
    text: str = ""
    products: list[dict[str, Any]] = field(default_factory=list)
    comparison: list[dict[str, Any]] = field(default_factory=list)
    details_for: dict[str, Any] | None = None
    trust: TrustAssessment | None = None
    prices: PriceAnalysis | None = None
    # Seller whose recorded prices were analyzed.
    seller: str | None = None
    orders: list[Order] = field(default_factory=list)
    in_cart: bool = False
    options: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    offline_reason: str | None = None
    agents: list[str] = field(default_factory=list)
    pause: Pause | None = None
    # What each agent did, in order.
    reports: list[AgentReport] = field(default_factory=list)


class ShoppingAssistant:
    def __init__(self, store: MemoryStore, on_event: Callable[[AgentEvent], None] | None = None):
        self.store = store
        self.orchestrator = Orchestrator(store, on_event)

    def respond(
        self, text: str, state: ConversationState, lang: str = "fr", plan: OrchestrationPlan | None = None
    ) -> Reply:
        """Answer a message. It may also be the answer the workflow is waiting for."""
        waiting = self.orchestrator.unfinished(state.thread) if state.pause else None
        if waiting and waiting.pause:
            response, context = self.orchestrator.resume(waiting, self._answer(text, state, lang))
        else:
            asked = state.pause is not None and state.pause.kind == "question"
            context = ShoppingContext(
                query=text, lang=lang, conversational=True, preferences=self._preferences(state),
                history=state.messages[-HISTORY_KEPT:], previous_request=state.request,
                previous_result=state.result, awaiting_answer=asked, details_cache=state.details,
            )
            self.drop(state)
            # Known before the work starts, so that a stopped turn can be found again.
            state.thread = uuid.uuid4().hex
            response, context = self.orchestrator.start(context, plan, state.thread)
        return self._finish(text, state, response, context)

    def resume(self, state: ConversationState, lang: str = "fr") -> Reply | None:
        """Continue a turn that was stopped or whose search failed. None if it no longer exists."""
        saved = self.orchestrator.unfinished(state.thread) if state.thread else None
        if saved is None:
            state.thread = state.pause = None
            return None
        response, context = self.orchestrator.resume(saved, {**self._answer("", state, lang), "retry": True})
        return self._finish(context.query, state, response, context)

    def unfinished(self) -> Unfinished | None:
        """A turn left unfinished by an earlier session."""
        return self.orchestrator.unfinished()

    def restore(self, saved: Unfinished, state: ConversationState) -> None:
        """Put the conversation back in the state it had when it stopped."""
        context = saved.context
        state.messages = list(context.history)
        state.request, state.result = context.previous_request, context.previous_result
        if saved.pause and saved.pause.kind == "question" and context.request:
            state.request = context.request
        if saved.pause:
            state.messages += [
                {"role": "user", "text": context.query}, {"role": "assistant", "text": saved.pause.text},
            ]
        state.thread, state.pause = saved.thread, saved.pause

    def drop(self, state: ConversationState) -> None:
        """Give up the unfinished turn, if any."""
        if state.thread:
            self.orchestrator.forget(state.thread)
        state.thread = state.pause = None

    def _preferences(self, state: ConversationState) -> dict[str, Any]:
        return {**self.store.preferences(), **state.defaults}

    def _answer(self, text: str, state: ConversationState, lang: str) -> dict[str, Any]:
        return {
            "text": text, "history": state.messages[-HISTORY_KEPT:],
            "preferences": self._preferences(state), "lang": lang,
        }

    def _finish(
        self, text: str, state: ConversationState, response: ShoppingResponse, context: ShoppingContext
    ) -> Reply:
        state.pause = response.pause
        if response.pause is None:
            state.thread = None
        state.details.update(context.details_cache)
        result = response.result
        # An empty search keeps the products on screen usable for follow-ups.
        if result and (result["recommendations"] or not state.result):
            state.request, state.result = context.request, result
        elif response.pause and response.pause.kind == "question" and context.request:
            state.request = context.request
        if result and result["recommendations"]:
            self.store.add_search(context.request.raw_query, result)
        state.messages += [{"role": "user", "text": text}, {"role": "assistant", "text": response.text}]
        return Reply(
            text=response.text, products=result["recommendations"] if result else [],
            comparison=response.comparison, details_for=response.details_for,
            trust=response.trust, prices=response.prices, seller=response.prices and response.prices.seller, orders=response.orders,
            in_cart=response.in_cart, options=response.options,
            result=result, offline_reason=response.offline_reason, agents=response.agents,
            pause=response.pause, reports=response.reports,
        )
