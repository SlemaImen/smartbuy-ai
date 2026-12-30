"""Decide which agents a message needs: with a language model, or with keywords."""

import json

from qavyn.ai.agents.base import LLMAgent, model_for
from qavyn.ai.prompts.prompts import ORCHESTRATOR_PROMPT
from qavyn.application.dto.agent_result import AgentName, OrchestrationPlan
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.follow_up import BUY, CHEAPER, COMPARE, DETAILS, FAVORITE, ORDERS, PRICES, SMALL_TALK, THANKS, TRUST, find_ranks, next_request
from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.config.translations import t

SEARCH_CHAIN: list[AgentName] = [
    "preference_agent", "search_agent", "filtering_agent", "evaluation_agent", "recommendation_agent",
]
ORDER: list[AgentName] = [
    "preference_agent", "search_agent", "filtering_agent", "evaluation_agent",
    "comparison_agent", "research_agent", "trust_agent", "price_agent", "order_agent", "recommendation_agent",
]
LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic", "de": "German"}


def complete_plan(plan: OrchestrationPlan, has_products: bool, may_ask: bool = True) -> OrchestrationPlan:
    """Make a model's plan runnable: right order, no missing prerequisite, no forbidden question."""
    agents = set(plan.agents)
    question = plan.question if may_ask else None
    if question:
        return plan.model_copy(update={"agents": [], "answer": None, "options": plan.options[:4]})
    # A purchase is only prepared from the cart, never from a message.
    agents.discard("checkout_agent")
    if "order_agent" in agents:
        return plan.model_copy(update={
            "agents": ["order_agent", "recommendation_agent"], "question": None, "options": [], "answer": None,
        })
    refused_question = bool(plan.question)
    needs_search = agents & {"preference_agent", "search_agent", "filtering_agent", "evaluation_agent"}
    if needs_search or refused_question or (agents and not has_products):
        agents |= set(SEARCH_CHAIN)
        # Details belong to a product already on screen: a paid request is never made on a guess.
        agents -= {"research_agent", "trust_agent", "price_agent"}
    elif agents:
        agents.add("recommendation_agent")
    return plan.model_copy(update={
        "agents": [name for name in ORDER if name in agents],
        "question": None, "options": [], "answer": None if agents else plan.answer,
    })


def keyword_plan(context: ShoppingContext) -> OrchestrationPlan:
    """Plan without a language model."""
    text = context.query.lower()
    ranks = find_ranks(text)
    result = context.previous_result

    if SMALL_TALK.fullmatch(text):
        return OrchestrationPlan(agents=[], answer=t("chat_thanks" if THANKS.search(text) else "chat_welcome", context.lang))
    if ORDERS.search(text):
        return OrchestrationPlan(agents=["order_agent"])
    if result and len(ranks) == 1 and BUY.search(text):
        if all(p["rank"] != ranks[0] for p in result["recommendations"]):
            return OrchestrationPlan(agents=[], answer=t("chat_bad_rank", context.lang))
        return OrchestrationPlan(agents=[], cart_rank=ranks[0], answer=t("chat_in_cart", context.lang))
    if result and len(ranks) == 1 and FAVORITE.search(text):
        if all(p["rank"] != ranks[0] for p in result["recommendations"]):
            return OrchestrationPlan(agents=[], answer=t("chat_bad_rank", context.lang))
        return OrchestrationPlan(agents=[], favorite_rank=ranks[0])
    if result and len(ranks) >= 2 and COMPARE.search(text):
        return OrchestrationPlan(agents=["comparison_agent"], ranks=ranks)
    if result and ranks and PRICES.search(text):
        return OrchestrationPlan(agents=["price_agent"], ranks=ranks[:1])
    if result and ranks and TRUST.search(text):
        return OrchestrationPlan(agents=["trust_agent"], ranks=ranks[:1])
    if result and ranks and DETAILS.search(text):
        return OrchestrationPlan(agents=["research_agent"], ranks=ranks[:1])

    products = result["recommendations"] if result else []
    if products and CHEAPER.search(text):
        cheapest = min(products, key=lambda p: p["total_price"])
        if cheapest is products[0]:
            return OrchestrationPlan(agents=[], answer=t(
                "chat_already_cheapest", context.lang, rank=1, price=f"{cheapest['total_price']:.2f}"
            ))

    request = next_request(context.query, context.previous_request, products, context.awaiting_answer)
    if request.hard_constraints.max_budget is None and context.previous_request is None \
            and not context.preferences.get("max_budget"):
        # Kept so that the answer completes this request.
        context.request = request
        return OrchestrationPlan(
            agents=[], question=t("ask_budget", context.lang),
            options=["300 €", "600 €", "1000 €", t("no_matter", context.lang)],
        )
    agents = [n for n in ORDER if n in SEARCH_CHAIN or (n == "comparison_agent" and COMPARE.search(text))]
    return OrchestrationPlan(agents=agents)


class LLMPlanner:
    """Asks the language model for a plan, once per message."""

    def __init__(self, context: ShoppingContext):
        self.context = context
        model = model_for(context)
        self.agent = model and LLMAgent(
            context, "planner", "Chooses the agents.", ORCHESTRATOR_PROMPT, OrchestrationPlan, self._accept, model,
        )

    def _accept(self, plan: OrchestrationPlan) -> OrchestrationPlan:
        if plan.delivery_country and plan.delivery_country not in SUPPORTED_COUNTRIES:
            raise ValueError(f"Supported countries: {', '.join(SUPPORTED_COUNTRIES)}")
        if not (plan.agents or plan.question or plan.answer or plan.favorite_rank or plan.cart_rank
                or plan.note or plan.delivery_country):
            raise ValueError("Choose at least one agent, a question or a direct answer.")
        plan = complete_plan(plan, bool(self.context.products), may_ask=not self.context.awaiting_answer)
        if "search_agent" not in plan.agents:
            for rank in [*plan.ranks, *filter(None, (plan.favorite_rank, plan.cart_rank))]:
                self.context.product(rank)
        return plan

    def plan(self) -> OrchestrationPlan | None:
        if self.agent is None:
            return None
        plan = self.agent.ask(json.dumps(self._task(), ensure_ascii=False))
        return plan if isinstance(plan, OrchestrationPlan) else None

    def _task(self) -> dict:
        context = self.context
        return {
            "message": context.query,
            "interface_language": LANGUAGES.get(context.lang, "French"),
            "may_ask": not context.awaiting_answer,
            "remembered_notes": context.preferences.get("notes", []),
            "conversation": context.history,
            "current_criteria": context.previous_request and context.previous_request.model_dump(
                exclude={"preferences", "raw_query"}, exclude_none=True
            ),
            "products_on_screen": [
                {"rank": p["rank"], "name": p["name"], "total_price": p["total_price"], "score": p["score"]}
                for p in context.products[:8]
            ],
        }
