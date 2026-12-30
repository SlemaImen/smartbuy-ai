"""User Preference Agent: from a natural-language message to structured criteria."""

import json

from qavyn.ai.agents.base import HybridAgent, RuleAgent, model_for
from qavyn.ai.prompts.prompts import PREFERENCE_PROMPT
from qavyn.application.dto.agent_result import AgentReport
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.follow_up import next_request
from qavyn.application.services.request_analyzer import ExtractedRequest
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from smolagents import tool

NAME = "preference_agent"
DESCRIPTION = "Turns the person's message into structured mandatory and optional purchase criteria."


def _store(context: ShoppingContext, request: CustomerRequest) -> AgentReport:
    context.request = request
    limits = request.hard_constraints.model_dump(exclude_none=True)
    mandatory = {**limits, **({"brands": request.brands} if request.brands else {}),
                 **({"excluded_brands": request.excluded_brands} if request.excluded_brands else {}),
                 **({"stores": request.stores} if request.stores else {})}
    return AgentReport(
        agent=NAME, summary=f"{request.category}, {len(mandatory)} mandatory criteria",
        data={"category": request.category, "mandatory": mandatory,
              "optional": {"priorities": request.priorities, "use_case": request.use_case}},
    )


def _from_keywords(context: ShoppingContext) -> AgentReport:
    products = context.previous_result["recommendations"] if context.previous_result else []
    return _store(
        context, next_request(context.query, context.previous_request, products, context.awaiting_answer)
    )


def _task(context: ShoppingContext) -> str:
    data = {"message": context.query, "delivery_country": context.preferences.get("country", "BE")}
    if context.previous_request:
        data["current_criteria"] = context.previous_request.model_dump(
            exclude={"preferences", "raw_query"}, exclude_none=True
        )
    if context.history:
        data["conversation"] = context.history
    if context.previous_result and context.previous_result["recommendations"]:
        top = context.previous_result["recommendations"][0]
        data["best_product_on_screen"] = {"name": top["name"], "total_price": top["total_price"]}
    return json.dumps(data, ensure_ascii=False)


def create_preference_agent(context: ShoppingContext):
    model = model_for(context)
    if model is None:
        @tool
        def read_criteria() -> str:
            """Extract the purchase criteria from the message with keywords."""
            report = _from_keywords(context)
            context.reports.append(report)
            return report.model_dump_json()

        return RuleAgent(context, NAME, DESCRIPTION, read_criteria)

    def accept(extracted: ExtractedRequest) -> AgentReport:
        # In a conversation the message can be a mere "cheaper", so the search terms name the request.
        return _store(context, extracted.to_request(
            extracted.search_terms if context.conversational else context.query
        ))

    return HybridAgent(
        context, NAME, DESCRIPTION, PREFERENCE_PROMPT, ExtractedRequest, accept, model,
        task=lambda: _task(context), fallback=lambda: _from_keywords(context),
    )
