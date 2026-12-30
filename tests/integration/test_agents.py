"""Each specialized agent on its own, run through SmolAgents without a language model."""

import json

import pytest
from smolagents import MultiStepAgent

from qavyn.ai import agents
from qavyn.ai.agents.base import LLMAgent, tool_inputs
from qavyn.application.dto.agent_result import AgentReport, OrchestrationPlan
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.services.advice import check_advice
from qavyn.application.services.preference_service import apply_preferences
from qavyn.application.services.request_analyzer import ExtractedRequest, RequestAnalyzer
from qavyn.application.use_cases import research_product
from qavyn.application.use_cases import search_products
from qavyn.domain.services.comparison_service import best_value, compare, highlights
from qavyn.infrastructure.external.serpapi.google_shopping import GoogleShoppingSearch, SerpApiError
from tests.fakes import FakeModel, fake_search


@pytest.fixture(autouse=True)
def offers(monkeypatch):
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())


def make(query="smartphone max 900 euros", **values):
    context = ShoppingContext(query=query, **values)
    context.request = RequestAnalyzer().analyze_offline(query)
    context.effective_request = apply_preferences(context.request, {})
    return context


def run(context, name):
    agent = getattr(agents, f"create_{name}")(context)
    assert isinstance(agent, MultiStepAgent) and agent.name == name and agent.description
    message = agent("Do your job.")
    report = context.last_report(name)
    # What the orchestrator receives is the validated report itself.
    assert isinstance(report, AgentReport) and report.model_dump_json() in message
    return report


def run_until(context, *names):
    return [run(context, name) for name in names][-1]


def test_preference_agent_separates_mandatory_and_optional():
    context = ShoppingContext(query="laptop pour programmer, 16 Go RAM, pas cher, max 1000 euros, sans HP")
    report = run(context, "preference_agent")
    assert report.data["mandatory"] == {"max_budget": 1000, "min_ram_gb": 16, "excluded_brands": ["HP"]}
    assert report.data["optional"] == {"priorities": ["price"], "use_case": "programming"}
    assert context.request.category == "laptop"


def test_preference_agent_validates_the_model_answer(monkeypatch):
    good = dict.fromkeys(ExtractedRequest.model_fields) | {
        "search_terms": "samsung phone", "category": "smartphone", "brands": ["Samsung"],
        "excluded_brands": [], "stores": [], "priorities": [], "max_budget": 400,
    }
    model = FakeModel([{**good, "condition": "broken"}, good])
    monkeypatch.setattr("qavyn.ai.agents.base.get_model", lambda effort: model)
    context = ShoppingContext(query="un samsung à 400")
    report = run(context, "preference_agent")
    assert report.status == "ok" and not report.used_fallback and model.calls == 2
    assert context.request.brands == ["Samsung"] and context.request.raw_query == "un samsung à 400"


def test_preference_agent_falls_back_after_invalid_answers(monkeypatch):
    model = FakeModel([{"nonsense": 1}, {"search_terms": 3}])
    monkeypatch.setattr("qavyn.ai.agents.base.get_model", lambda effort: model)
    context = ShoppingContext(query="smartphone max 300 euros")
    assert run(context, "preference_agent").used_fallback
    assert context.request.hard_constraints.max_budget == 300 and model.calls == 2


def test_search_agent_normalizes_and_reports_missing_data():
    context = make()
    report = run(context, "search_agent")
    assert report.status == "ok" and report.data["found"] == len(context.found) == 4
    assert report.data["incomplete"] == 4  # no offer gives battery, warranty and shipping


def test_search_agent_reports_an_empty_search(monkeypatch):
    monkeypatch.setattr(search_products, "search_google_shopping",
                        lambda q, country: GoogleShoppingSearch(products=[], status="no_results", message="None"))
    context = make()
    assert run(context, "search_agent").status == "empty" and context.search_notice == "None"


def test_filtering_agent_applies_the_budget_and_explains():
    context = make("smartphone max 400 euros")
    report = run_until(context, "search_agent", "filtering_agent")
    assert report.data == {"eligible": 2, "excluded": 2, "reasons": {"Budget exceeded": 2}}
    assert all(r.product.total_price <= 400 for r in context.accepted)
    assert all("Budget exceeded" in r.rejection_reasons[0] for r in context.rejected)


def test_evaluation_agent_ranks_and_survives_missing_data():
    context = make()
    run_until(context, "search_agent", "filtering_agent", "evaluation_agent")
    scores = [item.total_score for item in context.ranked]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 100 for s in scores)
    assert all("battery" in item.unknown_criteria for item in context.ranked)


def test_agent_crash_becomes_an_error_report():
    context = make()  # nothing was filtered: there is nothing to score
    report = run(context, "evaluation_agent")
    assert report.status == "error" and report.error_code == "agent_error"


def test_comparison_agent_lists_strengths_and_weaknesses():
    context = make()
    context.ranks = [1, 3]
    report = run_until(context, "search_agent", "filtering_agent", "evaluation_agent", "comparison_agent")
    assert [p["rank"] for p in report.data["products"]] == [1, 3] and report.data["price_gap"] > 0
    cheapest = next(p for p in report.data["products"] if p["rank"] == report.data["cheapest_rank"])
    assert "price" in cheapest["advantages"]
    context.ranks = [1, 42]
    assert run(context, "comparison_agent").error_code == "bad_rank"


def test_research_agent_handles_success_and_failure(monkeypatch):
    context = make()
    run_until(context, "search_agent", "filtering_agent", "evaluation_agent", "recommendation_agent")
    context.ranks = [next(p["rank"] for p in context.products if p["offer_id"] == "GS-a")]
    monkeypatch.setattr(research_product, "fetch_product_page", lambda token: {"stores": []})
    assert run(context, "research_agent").status == "ok" and context.details == {"stores": []}

    def fail(token):
        raise SerpApiError("down")
    monkeypatch.setattr(research_product, "fetch_product_page", fail)
    context.details_cache.clear()
    assert run(context, "research_agent").error_code == "details_unavailable"


def test_recommendation_agent_marks_the_notable_products():
    context = make()
    report = run_until(context, "search_agent", "filtering_agent", "evaluation_agent", "recommendation_agent")
    cheapest = min(context.products, key=lambda p: p["total_price"])
    assert report.data["best_overall"] == 1 and report.data["best_budget"] == cheapest["rank"]
    assert all(p["why"] for p in context.products)


def _product(rank, total, unknown=(), **breakdown):
    scores = {"price": 0, "performance": 0, "reviews": 0, "battery": 0, "warranty": 0, **breakdown}
    return {"rank": rank, "name": f"P{rank}", "total_price": total, "score": 100 - rank,
            "breakdown": scores, "unknown_criteria": list(unknown)}


def test_best_value_needs_enough_data():
    blind = ("performance", "reviews", "battery", "warranty")
    assert best_value([_product(1, 10, blind), _product(2, 20, blind)]) is None
    assert best_value([_product(1, 10, blind), _product(2, 20, reviews=90)]) is None
    products = [_product(1, 500, price=0, reviews=95), _product(2, 200, price=80, reviews=90)]
    assert highlights(products).best_value == 2 and highlights([]).best_overall is None


def test_comparison_ignores_small_gaps_and_unknown_values():
    report = compare([_product(1, 100, ("battery",), reviews=90, price=100),
                      _product(2, 300, ("battery",), reviews=88, price=0)])
    assert report.products[0].advantages == ["price"] and report.products[1].disadvantages == ["price"]
    with pytest.raises(ValueError):
        compare([_product(1, 100)])


@pytest.mark.parametrize("text", ["Le #1 à 1 299,50 €.", "Le #2 coûte 100 € de moins que le #1.", "Budget de 1500 €."])
def test_advice_with_real_figures_is_accepted(text):
    assert check_advice(text, [_product(1, 1299.5), _product(2, 1199.5)], {"budget": 1500}) == text


@pytest.mark.parametrize("text", ["", "Le #3 est mieux.", "Seulement 45 € !", "Only €45."])
def test_advice_with_invented_facts_is_rejected(text):
    with pytest.raises(ValueError):
        check_advice(text, [_product(1, 1299.5), _product(2, 1199.5)], {"budget": 1500})


def test_tool_schema_follows_the_contract():
    inputs = tool_inputs(OrchestrationPlan)
    assert inputs["agents"]["type"] == "array" and "search_agent" in inputs["agents"]["items"]["enum"]
    assert inputs["question"]["type"] == "string" and inputs["question"]["nullable"]
    json.dumps(inputs)
    assert issubclass(LLMAgent, MultiStepAgent)
