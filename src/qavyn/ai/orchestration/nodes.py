"""The steps of the workflow: each one hands its work to an agent or to a small service."""

import logging
import re
import time
from typing import Any, Callable

from langgraph.config import get_stream_writer
from langgraph.types import Command, interrupt

from qavyn.ai.agents import (
    create_comparison_agent,
    create_evaluation_agent,
    create_filtering_agent,
    create_preference_agent,
    create_checkout_agent,
    create_order_agent,
    create_price_agent,
    create_recommendation_agent,
    create_research_agent,
    create_search_agent,
    create_trust_agent,
)
from qavyn.ai.orchestration.planning import LLMPlanner, keyword_plan
from qavyn.ai.orchestration.routing import next_agent
from qavyn.ai.orchestration.state import WorkflowState, load, new_state
from qavyn.application.dto.agent_result import (
    AgentEvent,
    AgentName,
    AgentReport,
    OrchestrationPlan,
    Pause,
    Remark,
)
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.follow_up import NO, RETRY, YES
from qavyn.application.services.preference_service import apply_preferences, usual_budget
from qavyn.application.services.relaxation import propose, relax
from qavyn.application.services.search_strategy import SearchTask, broaden, plan_searches
from qavyn.application.use_cases.manage_orders import OrderManager
from qavyn.application.use_cases.purchase_products import CheckoutManager
from qavyn.application.use_cases.search_products import unique_offers
from qavyn.config.translations import t
from qavyn.domain.entities.product import NormalizedProduct
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore

logger = logging.getLogger(__name__)


MAX_NOTES = 10
FACTORIES: dict[AgentName, Callable[[ShoppingContext], Any]] = {
    "preference_agent": create_preference_agent, "search_agent": create_search_agent,
    "filtering_agent": create_filtering_agent, "evaluation_agent": create_evaluation_agent,
    "comparison_agent": create_comparison_agent, "research_agent": create_research_agent,
    "trust_agent": create_trust_agent, "price_agent": create_price_agent,
    "recommendation_agent": create_recommendation_agent,
    "checkout_agent": create_checkout_agent, "order_agent": create_order_agent,
}
TASKS: dict[AgentName, str] = {
    "preference_agent": "Extract the purchase criteria from the message.",
    "search_agent": "Search live offers for the structured request.",
    "filtering_agent": "Remove the offers that break a mandatory criterion.",
    "evaluation_agent": "Score and rank the eligible offers.",
    "comparison_agent": "Compare the requested products.",
    "research_agent": "Fetch the details of the requested product.",
    "trust_agent": "Check the seller, reviews, warranty and returns of the requested product.",
    "price_agent": "Analyze the recorded prices of the requested product.",
    "checkout_agent": "Verify and prepare the requested purchase. Do not buy anything.",
    "order_agent": "Get the reference and status of the orders.",
    "recommendation_agent": "Present and explain the recommendations.",
}


def _emit(event: AgentEvent) -> None:
    get_stream_writer()(event)


def run_agent(
    context: ShoppingContext, name: AgentName, label: str | None = None, manager: Any = None,
) -> AgentReport:
    """Delegate to one SmolAgents agent and return its report. Never raises."""
    _emit(AgentEvent(agent=name, state="start", label=label))
    started = time.perf_counter()
    try:
        agent = FACTORIES[name](context, manager) if manager else FACTORIES[name](context)
        agent(TASKS[name])
        report = context.last_report(name)
    except Exception:
        logger.exception("%s crashed", name)
        report = None
    if report is None:
        report = AgentReport(agent=name, status="error", error_code="agent_error", summary="No report")
        context.reports.append(report)
    logger.info(
        "%s: status=%s fallback=%s duration=%.2fs", name, report.status, report.used_fallback,
        time.perf_counter() - started,
    )
    _emit(AgentEvent(agent=name, state="done", label=label, report=report))
    return report


def _after(state: WorkflowState, name: AgentName) -> dict[str, Any]:
    """Progress once an agent has run."""
    todo = state["todo"]
    return {
        "todo": todo[todo.index(name) + 1:] if name in todo else todo,
        "ran": state["ran"] if name in state["ran"] else [*state["ran"], name],
    }


# ── Plan and memory ─────────────────────────────────────────────────────

def plan_turn(state: WorkflowState) -> Command:
    context = load(state)
    plan = state["plan"] and OrchestrationPlan.model_validate(state["plan"])
    if plan is None:
        _emit(AgentEvent(agent="orchestrator", state="start"))
        plan = LLMPlanner(context).plan()
        if plan is None and context.llm_failure == "refusal":
            context.llm_failure = None
            plan = OrchestrationPlan(agents=[], answer=t("chat_refusal", context.lang))
        plan = plan or keyword_plan(context)
        _emit(AgentEvent(agent="orchestrator", state="done"))
    context.ranks = plan.ranks
    logger.info("Plan: %s", ", ".join(plan.agents) or ("question" if plan.question else "direct answer"))
    return Command(
        update={"context": context.dump(), "plan": plan.model_dump(), "todo": plan.agents},
        goto="ask_user" if plan.question else "remember",
    )


def _new_turn(state: WorkflowState, answer: dict[str, Any], **changes: Any) -> Command:
    """The person wrote something else than the expected answer: plan again with what is known."""
    context = load(state).next_turn(
        answer["text"], history=answer["history"], preferences=answer["preferences"], lang=answer["lang"], **changes
    )
    return Command(update=new_state(context), goto="plan")


def ask_user(state: WorkflowState) -> Command:
    plan = OrchestrationPlan.model_validate(state["plan"])
    answer = interrupt(Pause(kind="question", text=plan.question, options=plan.options).model_dump())
    return _new_turn(state, answer, awaiting_answer=True)


def _remember(store: MemoryStore, plan: OrchestrationPlan) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    if plan.delivery_country:
        updates["country"] = plan.delivery_country
    if plan.note:
        updates["notes"] = [*store.preferences().get("notes", []), plan.note[:200]][-MAX_NOTES:]
    if updates:
        store.set_preferences(updates)
    return updates


def _memory_nodes(store: MemoryStore | None):
    def save_favorite(context: ShoppingContext, rank: int) -> None:
        store.add_favorite(context.product(rank))

    def add_to_cart(context: ShoppingContext, rank: int) -> None:
        item = PurchaseStore(store.path).add(context.product(rank))
        context.in_cart = True
        context.remarks.append(Remark(key="remark_cart", values={"name": re.sub(r"[][*_`<>!$]", " ", item.name[:80])}))

    def remember(state: WorkflowState) -> dict[str, Any]:
        if store is None:
            return {}
        context, plan = load(state), OrchestrationPlan.model_validate(state["plan"])
        context.preferences = {**context.preferences, **_remember(store, plan)}
        # The rank designates a product on screen, or else one the search is about to find.
        if any(p["rank"] == plan.favorite_rank for p in context.products):
            save_favorite(context, plan.favorite_rank)
            plan.favorite_rank = None
        if any(p["rank"] == plan.cart_rank for p in context.products):
            add_to_cart(context, plan.cart_rank)
            plan.cart_rank = None
        return {"context": context.dump(), "plan": plan.model_dump()}

    def finish(state: WorkflowState) -> dict[str, Any]:
        plan = state["plan"] or {}
        favorite, cart = plan.get("favorite_rank"), plan.get("cart_rank")
        if not store or state["error"] or not (favorite or cart):
            return {}
        context = load(state)
        ranks = {p["rank"] for p in context.products}
        if favorite in ranks:
            save_favorite(context, favorite)
        if cart in ranks:
            add_to_cart(context, cart)
        return {"context": context.dump()}

    return remember, finish


# ── Agents ──────────────────────────────────────────────────────────────

def _agent_node(name: AgentName):
    def node(state: WorkflowState) -> dict[str, Any]:
        context = load(state)
        report = run_agent(context, name)
        update = {"context": context.dump(), **_after(state, name)}
        # A failed comparison does not invalidate the ranking.
        if report.status == "error" and not (name == "comparison_agent" and context.ranked):
            update["error"] = report.error_code or "agent_error"
        return update

    return node


def _price_node(store: MemoryStore | None):
    """The price agent, with the prices recorded for the product before and saved after."""
    def node(state: WorkflowState) -> dict[str, Any]:
        context = load(state)
        product = next((p for p in context.products if p["rank"] in context.ranks[:1]), None)
        if store and product:
            context.price_history = store.price_history(product["offer_id"], product.get("seller_name"))
            context.price_target = store.target(product["offer_id"])
        known = len(context.price_history)
        report = run_agent(context, "price_agent")
        if store and product:
            for point in context.price_history[known:]:
                store.record_price(product["offer_id"], point)
        update = {"context": context.dump(), **_after(state, "price_agent")}
        if report.status == "error":
            update["error"] = report.error_code or "agent_error"
        return update

    return node


def _purchase_nodes(store: MemoryStore | None):
    """Prepare, wait for the person's authorization, execute, then follow the order."""
    def managers(context: ShoppingContext) -> tuple[CheckoutManager, OrderManager]:
        purchases = PurchaseStore(store.path if store else None)
        return CheckoutManager(purchases, context.preferences), OrderManager(purchases)

    def prepare(state: WorkflowState) -> dict[str, Any]:
        context = load(state)
        report = run_agent(context, "checkout_agent", manager=managers(context)[0])
        return {
            "context": context.dump(), **_after(state, "checkout_agent"),
            "error": (report.error_code or "agent_error") if report.status == "error" else None,
        }

    def authorize(state: WorkflowState) -> dict[str, Any]:
        """Continues only with an authorization recorded by the interface: a text such as "yes" is refused."""
        context = load(state)
        answer = interrupt(Pause(kind="authorization", text=t("ask_authorization", context.lang)).model_dump())
        try:
            context.order = managers(context)[0].execute(context.checkout.id, str(answer.get("authorization") or ""))
        except PurchaseRefused as exc:
            return {"error": exc.reason}
        return {"context": context.dump(), "todo": ["order_agent"]}

    def follow(state: WorkflowState) -> dict[str, Any]:
        context = load(state)
        report = run_agent(context, "order_agent", manager=managers(context)[1])
        return {
            "context": context.dump(), **_after(state, "order_agent"),
            "error": (report.error_code or "agent_error") if report.status == "error" else None,
        }

    return prepare, authorize, follow


def relax_criterion(state: WorkflowState) -> Command:
    context = load(state)
    request = context.effective_request
    change = propose(context.rejected, request)
    values = {"count": change.count, "value": f"{change.value or 0:g}"}
    if change.criterion in ("stores", "brands"):
        values["value"] = f" {t('or', context.lang)} ".join(getattr(request, change.criterion))
    yes, no = t("answer_yes", context.lang), t("answer_no", context.lang)
    question = t(f"relax_ask_{change.criterion}", context.lang, **values)
    answer = interrupt(Pause(kind="validation", text=question, options=[yes, no]).model_dump())

    text = answer["text"].strip().lower()
    accepted = answer.get("retry") or text == yes.lower() or YES.fullmatch(text)
    if not accepted and text != no.lower() and not NO.fullmatch(text):
        return _new_turn(state, answer)
    context.llm_failure = None
    if not accepted:
        update = {"context": context.dump(), "relaxed": True}
        return Command(update=update, goto=next_agent({**state, **update}))
    context.request = relax(context.request, change)
    context.effective_request = relax(request, change)
    context.remarks.append(Remark(key=f"relax_done_{change.criterion}", values=values))
    # The offers are already there: only the filter runs again, no new paid search.
    return Command(update={"context": context.dump(), "relaxed": True}, goto="filtering_agent")


# ── Search: parallel, merged, widened once ──────────────────────────────

def prepare_search(state: WorkflowState) -> dict[str, Any]:
    context = load(state)
    if budget := usual_budget(context.request, context.preferences):
        context.request = context.request.model_copy(update={
            "hard_constraints": context.request.hard_constraints.model_copy(update={"max_budget": float(budget)}),
        })
        context.remarks.append(Remark(key="remark_budget", values={"value": f"{budget:g}"}))
    context.effective_request = apply_preferences(context.request, context.preferences)
    searches = [task.model_dump() for task in plan_searches(context.effective_request)]
    return {"context": context.dump(), "searches": searches, "attempt": state.get("attempt", 0) + 1}


def search(payload: dict[str, Any]) -> dict[str, Any]:
    """One branch of the search. Branches run at the same time, each on its own copy of the context."""
    context = ShoppingContext.model_validate(payload["context"])
    task = SearchTask.model_validate(payload["task"])
    context.effective_request = context.effective_request.model_copy(update={"search_terms": task.terms})
    report = run_agent(context, "search_agent", task.label)
    return {"batches": [{
        "attempt": payload["attempt"], "label": task.label,
        "status": "crashed" if report.status == "error" else context.search_status,
        "notice": context.search_notice, "products": [p.model_dump(mode="json") for p in context.found],
    }]}


def merge_searches(state: WorkflowState) -> dict[str, Any]:
    context = load(state)
    order = [task["label"] for task in state["searches"]]
    batches = sorted(
        (b for b in state["batches"] if b["attempt"] == state["attempt"]), key=lambda b: order.index(b["label"])
    )
    products = [NormalizedProduct.model_validate(p) for batch in batches for p in batch["products"]]
    context.found = unique_offers(products, context.effective_request.stores) if len(batches) > 1 else products
    statuses = [b["status"] for b in batches]
    status = next((s for s in ("live", "missing_key", "demo_limit", "error", "crashed") if s in statuses), "no_results")
    context.search_status = "error" if status == "crashed" else status
    context.search_notice = None if products else next((b["notice"] for b in batches if b["notice"]), None)

    unanswered = [b["label"] for b in batches if b["status"] in ("error", "crashed") and b["label"]]
    if products and unanswered:
        context.remarks.append(Remark(key="remark_partial", values={"names": ", ".join(unanswered)}))
    incomplete = sum(bool(p.missing_fields) for p in context.found)
    context.reports.append(AgentReport(
        agent="search_agent", status="error" if status == "crashed" else "ok" if products else "empty",
        summary=context.search_notice or f"{len(context.found)} offers, {incomplete} with missing data",
        data={
            "found": len(context.found), "incomplete": incomplete, "search_status": context.search_status,
            "searches": [{"label": b["label"], "found": len(b["products"]), "status": b["status"]} for b in batches],
        },
    ))
    return {
        "context": context.dump(), **_after(state, "search_agent"),
        "error": "agent_error" if status == "crashed" else None,
    }


def broaden_search(state: WorkflowState) -> dict[str, Any]:
    """Nothing was found: search once more with more general words."""
    context = load(state)
    terms = broaden(context.effective_request)
    context.effective_request = context.effective_request.model_copy(update={"search_terms": terms})
    context.remarks.append(Remark(key="remark_broadened", values={"terms": terms}))
    return {
        "context": context.dump(), "broadened": True, "attempt": state["attempt"] + 1,
        "searches": [task.model_dump() for task in plan_searches(context.effective_request)],
    }


def search_failed(state: WorkflowState) -> Command:
    context = load(state)
    retry = t("retry", context.lang)
    answer = interrupt(Pause(kind="failed", text=t("search_error", context.lang), options=[retry]).model_dump())
    text = answer["text"].strip().lower()
    if not (answer.get("retry") or text == retry.lower() or RETRY.fullmatch(text)):
        return _new_turn(state, answer)
    context.llm_failure = None
    return Command(update={"context": context.dump()}, goto="prepare_search")
