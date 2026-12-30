"""Delegation, agent-to-agent communication, fallbacks and the complete workflow."""

import json

import httpx2
import openai
import pytest
from smolagents import ToolCallingAgent

from qavyn.ai.orchestration import graph, nodes
from qavyn.ai.orchestration.orchestrator import Orchestrator
from qavyn.ai.orchestration.planning import SEARCH_CHAIN, complete_plan, keyword_plan
from qavyn.ai.tools import comparison_tool
from qavyn.ai.tools import evaluation_tool
from qavyn.ai.tools import search_tool
from qavyn.application.dto.agent_result import OrchestrationPlan
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.application.use_cases import search_products
from qavyn.application.workflows import shopping_workflow
from qavyn.infrastructure.external.llm import llm_client
from qavyn.infrastructure.external.llm.llm_client import LLMUnavailable, OpenAICompatibleModel
from qavyn.infrastructure.external.serpapi.google_shopping import GoogleShoppingSearch
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from tests.fakes import FakeModel, fake_search


@pytest.fixture(autouse=True)
def searches(monkeypatch):
    calls = []
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search(calls))
    return calls


def chat(query, previous=None, plan=None, **values):
    context = ShoppingContext(query=query, conversational=True, previous_result=previous, **values)
    response, context = Orchestrator(MemoryStore()).start(context, plan)
    return context, response


def test_every_specialist_is_a_smolagents_agent():
    agents = [create(ShoppingContext(query="x")) for create in graph.FACTORIES.values()]
    assert len(agents) == 11 and all(isinstance(agent, ToolCallingAgent) for agent in agents)


def test_simple_search_does_not_call_every_agent():
    steps = []
    result = shopping_workflow.run_pipeline("smartphone max 900 euros", on_step=steps.append)
    assert result["agents"] == SEARCH_CHAIN and result["recommendations"]
    assert steps == ["analyze", "search", "filter", "scoring", "recommend"]


def test_structured_request_skips_the_preference_agent():
    request = shopping_workflow.understand_request("smartphone max 900 euros")
    result = shopping_workflow.run_pipeline("smartphone", request=request)
    assert "preference_agent" not in result["agents"]
    assert result["request"]["hard_constraints"]["max_budget"] == 900


def test_agents_exchange_data_through_the_context():
    context, response = chat("compare les smartphones max 900 euros")
    assert response.agents == [
        "preference_agent", "search_agent", "filtering_agent", "evaluation_agent",
        "comparison_agent", "recommendation_agent",
    ]
    assert context.request.hard_constraints.max_budget == 900
    assert len(context.found) == len(context.accepted) + len(context.rejected)
    assert [i.product.offer_id for i in context.ranked] == [p["offer_id"] for p in response.result["recommendations"]]
    assert [p["rank"] for p in response.comparison] == [1, 2, 3] and response.text


def test_products_on_screen_are_compared_without_a_search(searches):
    previous = shopping_workflow.run_pipeline("smartphone max 900 euros")
    _, response = chat("compare le 1 et le 3", previous)
    assert response.agents == ["comparison_agent"] and len(searches) == 1
    assert [p["rank"] for p in response.comparison] == [1, 3]


@pytest.mark.parametrize("status", ["no_results", "missing_key"])
def test_empty_search_skips_the_useless_agents(monkeypatch, status):
    monkeypatch.setattr(search_products, "search_google_shopping",
                        lambda q, country: GoogleShoppingSearch(products=[], status=status, message="Nothing"))
    _, response = chat("smartphone max 900 euros")
    assert response.agents == ["preference_agent", "search_agent", "recommendation_agent"]
    assert response.result["message"] == "Nothing" and response.text


def test_impossible_budget_explains_the_exclusions():
    _, response = chat("smartphone max 5 euros")
    assert "evaluation_agent" not in response.agents and not response.result["recommendations"]
    assert len(response.result["rejected"]) == 4 and response.text


@pytest.mark.parametrize("module, function", [(search_tool, "find_products"), (evaluation_tool, "evaluate")])
def test_agent_failure_stops_the_chain_with_a_clear_answer(monkeypatch, module, function):
    def crash(*args):
        raise RuntimeError("boom")
    monkeypatch.setattr(module, function, crash)
    _, response = chat("smartphone max 900 euros")
    assert response.error_code == "agent_error" and response.text and "boom" not in response.text
    assert "recommendation_agent" not in response.agents
    result = shopping_workflow.run_pipeline("smartphone max 900 euros")
    assert result["search_status"] == "error" and result["recommendations"] == [] and result["message"]


def test_failed_comparison_keeps_the_ranking(monkeypatch):
    def crash(products):
        raise RuntimeError("boom")
    monkeypatch.setattr(comparison_tool, "compare", crash)
    _, response = chat("compare les smartphones max 900 euros")
    assert response.error_code is None and response.result["recommendations"] and not response.comparison


def test_plan_is_completed_and_ordered():
    plan = complete_plan(OrchestrationPlan(agents=["evaluation_agent", "comparison_agent"]), has_products=False)
    assert plan.agents == [*SEARCH_CHAIN[:4], "comparison_agent", "recommendation_agent"]
    plan = complete_plan(OrchestrationPlan(agents=["research_agent"], ranks=[1]), has_products=True)
    assert plan.agents == ["research_agent", "recommendation_agent"]
    # Without products there is nothing to research: no paid request on a guess.
    plan = complete_plan(OrchestrationPlan(agents=["research_agent"]), has_products=False)
    assert plan.agents == SEARCH_CHAIN
    plan = complete_plan(OrchestrationPlan(agents=[], question="Budget ?"), has_products=False, may_ask=False)
    assert plan.agents == SEARCH_CHAIN and plan.question is None


def test_keyword_plan_asks_the_budget_once():
    context = ShoppingContext(query="un smartphone")
    assert keyword_plan(context).question and context.request.category == "smartphone"
    context = ShoppingContext(query="un smartphone", previous_request=context.request, awaiting_answer=True)
    assert keyword_plan(context).agents == SEARCH_CHAIN


def test_keywords_handle_thanks_and_favorites_without_a_search(searches):
    previous = shopping_workflow.run_pipeline("smartphone max 900 euros")
    _, response = chat("Merci !", previous)
    assert response.text and not response.agents
    _, response = chat("garde le 2 en favori", previous)
    assert response.text and not response.agents and len(searches) == 1
    assert [p["offer_id"] for p in MemoryStore().favorites()] == [previous["recommendations"][1]["offer_id"]]
    chat("garde le 42 en favori", previous)
    assert len(MemoryStore().favorites()) == 1


def test_invalid_plan_falls_back_to_keywords(monkeypatch):
    model = FakeModel([{"agents": ["hacker_agent"]}, {"agents": "all"}, LLMUnavailable("connection")])
    monkeypatch.setattr("qavyn.ai.agents.base.get_model", lambda effort: model)
    _, response = chat("smartphone max 900 euros")
    assert response.agents == SEARCH_CHAIN and response.result["recommendations"]
    assert model.calls == 3 and response.offline_reason == "connection"


def test_unexpected_orchestration_error_is_contained(monkeypatch):
    def crash(context):
        raise RuntimeError("boom")
    monkeypatch.setattr(nodes, "keyword_plan", crash)
    _, response = chat("smartphone")
    assert response.error_code == "agent_error" and response.text


def test_provider_selection(monkeypatch):
    def none():
        raise LLMUnavailable("no_credentials")
    monkeypatch.setattr(llm_client, "get_client", none)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_API_BASE", "https://api.openai.com")
    monkeypatch.setenv("MODEL_ID", "some-model")
    model = llm_client.get_model()
    assert isinstance(model, OpenAICompatibleModel) and model.model_id == "some-model"
    assert str(model.client.base_url) == "https://api.openai.com/v1/"
    monkeypatch.setenv("OPENAI_API_KEY", "your-openai-api-key-here")
    with pytest.raises(LLMUnavailable, match="no_credentials"):
        llm_client.get_model()


@pytest.mark.parametrize(("status", "reason"), [(200, None), (401, "auth"), (429, "rate_limit"), (500, "api_error")])
def test_openai_compatible_model_over_http(monkeypatch, status, reason):
    """The real OpenAI SDK builds the request; only the network is simulated."""
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"error": {"message": "x"}})
        call = {"id": "c1", "type": "function",
                "function": {"name": "final_answer", "arguments": json.dumps({"agents": [], "ranks": [], "options": [], "answer": "Bonjour"})}}
        return httpx2.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 1, "model": "m",
            "choices": [{"index": 0, "finish_reason": "tool_calls",
                         "message": {"role": "assistant", "content": None, "tool_calls": [call]}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    client = openai.OpenAI(api_key="test", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    monkeypatch.setattr("qavyn.ai.agents.base.get_model", lambda effort: OpenAICompatibleModel("m", client=client, retry=False))
    _, response = chat("bonjour, un smartphone max 900 euros")
    assert len(requests) == 1 and requests[0]["tool_choice"] == "required"
    assert response.offline_reason == reason
    assert response.text == "Bonjour" if status == 200 else response.result["recommendations"]
