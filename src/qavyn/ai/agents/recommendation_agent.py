"""Recommendation Agent: the ranked recommendations and, in a conversation, the written advice."""

import json
from typing import Any

from qavyn.ai.agents.base import HybridAgent, RuleAgent, model_for
from qavyn.ai.prompts.prompts import RECOMMENDATION_PROMPT, RECOMMENDATION_TOOL_PROMPT
from qavyn.ai.tools.recommendation_tool import build_result, recommendation_tool
from qavyn.application.dto.agent_result import Advice, AgentReport
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.advice import check_advice, comparison_text, orders_text, price_text, search_text
from qavyn.config.translations import t

NAME = "recommendation_agent"
DESCRIPTION = "Presents the best products, explains the choice and answers questions about them."

LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic", "de": "German"}
PRODUCTS_SENT = 8
_FIELDS = (
    "rank", "name", "brand", "total_price", "condition", "score", "seller_name", "review_score",
    "review_count", "shipping_cost", "specs", "unknown_criteria", "breakdown",
)


def _facts(context: ShoppingContext) -> dict[str, Any]:
    result = context.result or context.previous_result or {}
    products = context.compared or context.products[:PRODUCTS_SENT]
    facts: dict[str, Any] = {
        "message": context.query,
        "interface_language": LANGUAGES.get(context.lang, "French"),
        "remembered_notes": context.preferences.get("notes", []),
        "conversation": context.history,
        "criteria": result.get("request"),
        "products": [{key: p.get(key) for key in _FIELDS} for p in products],
        "highlights": result.get("highlights"),
    }
    if context.result:
        facts["search"] = {
            "status": context.search_status, "notice": context.result.get("message"),
            "found": context.result["total_found"], "eligible": context.result["total_eligible"],
            "excluded_examples": [
                {"name": r["name"], "reasons": r["reasons"]} for r in context.result["rejected"][:5]
            ],
        }
    if context.comparison:
        facts["comparison"] = context.comparison.model_dump()
    if context.trust:
        facts["trust"] = context.trust.model_dump()
    if context.prices:
        facts["recorded_prices"] = context.prices.model_dump()
    if context.last_report("order_agent"):
        facts["orders"] = [
            {"merchant": o.merchant, "status": o.status, "simulated": o.simulated, "amount": o.spent, "reference": o.reference,
             "date": o.created_at.date().isoformat(), "items": [i.name for i in o.items]} for o in context.orders
        ]
    if context.details:
        facts["details"] = {
            "rank": context.details_for["rank"],
            **{k: v for k, v in context.details.items() if k != "images"},
        }
    return facts


def _amounts(context: ShoppingContext) -> list[Any]:
    """Sums of money the answer may mention besides the displayed prices."""
    result = context.result or context.previous_result or {}
    request = result.get("request") or {}
    stores = (context.details or {}).get("stores", [])
    prices = context.prices
    return [
        [o.spent for o in context.orders],
        prices and [prices.current, prices.first, prices.lowest, prices.highest, abs(prices.change), prices.target],
        context.query, [m["text"] for m in context.history if m["role"] == "user"],
        request.get("hard_constraints", {}).get("max_budget"),
        [p.get("shipping_cost") for p in context.products],
        [[s.get("price"), s.get("shipping"), s.get("total")] for s in stores],
        [r["reasons"] for r in result.get("rejected", []) if r["reasons"][0].startswith("Budget")],
    ]


def write_template(context: ShoppingContext) -> AgentReport:
    """Write the answer without a language model."""
    if context.last_report("order_agent"):
        context.advice = orders_text(context.orders, context.lang)
    elif context.comparison:
        context.advice = comparison_text(context.comparison, context.compared, context.lang)
    elif context.trust:
        context.advice = t(f"chat_trust_{context.trust.level}", context.lang, seller=context.trust.seller or "?")
    elif context.prices:
        context.advice = price_text(context.prices, context.lang)
    elif context.details_for:
        context.advice = t("chat_details", context.lang, rank=context.details_for["rank"])
    elif context.result:
        context.advice = search_text(context.result, context.lang)
    else:
        context.advice = t("chat_partial", context.lang)
    return AgentReport(agent=NAME, status="ok" if context.products else "empty", summary="Template text")


def create_recommendation_agent(context: ShoppingContext):
    model = model_for(context, effort="medium") if context.conversational else None
    if model is None:
        return RuleAgent(
            context,
            tool=recommendation_tool(context),
            name=NAME,
            description=DESCRIPTION,
            instructions=RECOMMENDATION_TOOL_PROMPT,
        )

    def prepare() -> None:
        # A question about the products on screen has no new search to present.
        if context.last_report("search_agent"):
            build_result(context)

    def accept(advice: Advice) -> AgentReport:
        context.advice = check_advice(advice.text, context.products, _amounts(context))
        return AgentReport(
            agent=NAME, status="ok" if context.products else "empty", summary="Advice written",
            data=(context.result or {}).get("highlights") or {},
        )

    return HybridAgent(
        context, NAME, DESCRIPTION, RECOMMENDATION_PROMPT, Advice, accept, model,
        task=lambda: json.dumps(_facts(context), ensure_ascii=False, default=str),
        fallback=lambda: write_template(context), prepare=prepare,
    )
