"""Conversation with the user: keeps its state and hands each message to the orchestrator."""

from dataclasses import dataclass, field
from typing import Any, Callable

from models.agent_contracts import OrchestrationPlan
from models.customer_request import CustomerRequest
from models.shopping_context import ShoppingContext
from orchestration.orchestrator import OrchestratorAgent
from tools.memory_store import MemoryStore

HISTORY_KEPT = 8


@dataclass
class ConversationState:
    messages: list[dict[str, str]] = field(default_factory=list)
    request: CustomerRequest | None = None
    result: dict[str, Any] | None = None
    awaiting_answer: bool = False
    details: dict[str, dict[str, Any]] = field(default_factory=dict)

    def load_result(self, result: dict[str, Any]) -> None:
        self.result = result
        self.request = CustomerRequest(**result["request"]) if result.get("request") else None


@dataclass
class Reply:
    text: str = ""
    products: list[dict[str, Any]] = field(default_factory=list)
    comparison: list[dict[str, Any]] = field(default_factory=list)
    details_for: dict[str, Any] | None = None
    options: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    offline_reason: str | None = None
    agents: list[str] = field(default_factory=list)


class ShoppingAssistant:
    def __init__(self, store: MemoryStore, on_step: Callable[[str], None] | None = None):
        self.store = store
        self.on_step = on_step or (lambda step: None)

    def respond(
        self, text: str, state: ConversationState, lang: str = "fr", plan: OrchestrationPlan | None = None
    ) -> Reply:
        context = ShoppingContext(
            query=text, lang=lang, conversational=True, preferences=self.store.preferences(),
            history=state.messages[-HISTORY_KEPT:], previous_request=state.request,
            previous_result=state.result, awaiting_answer=state.awaiting_answer,
            details_cache=state.details, on_step=self.on_step,
        )
        response = OrchestratorAgent(context, plan, self.store).handle()

        state.awaiting_answer = response.awaiting_answer
        result = response.result
        # An empty search keeps the products on screen usable for follow-ups.
        if result and (result["recommendations"] or not state.result):
            state.request, state.result = context.request, result
        elif state.awaiting_answer and context.request:
            state.request = context.request
        if result and result["recommendations"]:
            self.store.add_search(context.request.raw_query, result)
        state.messages += [{"role": "user", "text": text}, {"role": "assistant", "text": response.text}]
        return Reply(
            text=response.text, products=result["recommendations"] if result else [],
            comparison=response.comparison, details_for=response.details_for, options=response.options,
            result=result, offline_reason=response.offline_reason, agents=response.agents,
        )
