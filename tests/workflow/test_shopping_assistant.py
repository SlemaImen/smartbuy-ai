"""Dialogue tests. Claude is simulated at HTTP level, so the real SDK builds each request."""

import json

import anthropic
import httpx2
import pytest

from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.use_cases import research_product
from qavyn.application.use_cases import search_products
from qavyn.infrastructure.external.llm import llm_client
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from tests.fakes import fake_search

SEARCH = ["preference_agent", "search_agent", "filtering_agent", "evaluation_agent", "recommendation_agent"]


def answer(**values):
    return {
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "tool_use", "id": "toolu_1", "name": "final_answer", "input": values},
        ],
        "stop_reason": "tool_use",
    }


def plan(*agents, **values):
    return answer(**{
        "agents": list(agents), "ranks": [], "question": None, "options": [], "answer": None,
        "favorite_rank": None, "delivery_country": None, "note": None, **values,
    })


def criteria(**values):
    return answer(**{
        "search_terms": "smartphone", "category": "smartphone", "max_budget": 700, "min_ram_gb": None,
        "min_storage_gb": None, "storage_type": None, "condition": None, "delivery_country": None,
        "use_case": None, "brands": [], "excluded_brands": [], "stores": [], "priorities": [], **values,
    })


@pytest.fixture
def searches(monkeypatch):
    calls = []
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search(calls))
    return calls


@pytest.fixture
def claude(monkeypatch):
    """Queue replies; returns (queue, requests received)."""
    queue, requests = [], []

    def handler(request):
        requests.append(json.loads(request.content))
        reply = queue.pop(0)
        if isinstance(reply, int):
            return httpx2.Response(reply, json={"type": "error", "error": {"type": "x", "message": "x"}})
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}, **reply,
        })

    client = anthropic.Anthropic(
        api_key="test", max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
    )
    monkeypatch.setattr(llm_client, "get_client", lambda: client)
    return queue, requests


@pytest.fixture
def assistant():
    return ShoppingAssistant(MemoryStore())


def test_search_then_answer(claude, searches, assistant):
    queue, requests = claude
    queue += [plan(*SEARCH), criteria(), answer(text="Je prends le #1.")]
    reply = assistant.respond("un smartphone à 700 euros max", ConversationState())

    assert reply.text == "Je prends le #1." and reply.agents == SEARCH and reply.offline_reason is None
    assert reply.products and all(p["total_price"] <= 700 for p in reply.products)
    # Three model calls for five agents: filtering and scoring cost none.
    assert len(searches) == 1 and len(requests) == 3
    for request in requests:
        tool = request["tools"][-1]
        assert request["fallbacks"] == "default" and request["tool_choice"]["type"] == "auto"
        assert tool["strict"] and set(tool["input_schema"]["required"]) == set(tool["input_schema"]["properties"])
        assert "nullable" not in json.dumps(request["tools"])


def test_follow_up_sends_the_conversation_and_the_current_criteria(claude, searches, assistant):
    queue, requests = claude
    queue += [plan(*SEARCH), criteria(), answer(text="Voici."),
              plan(*SEARCH), criteria(max_budget=200), answer(text="Moins cher.")]
    state = ConversationState()
    assistant.respond("un smartphone", state)
    reply = assistant.respond("moins cher", state)
    assert reply.products and all(p["total_price"] <= 200 for p in reply.products)
    sent = json.dumps(requests[4]["messages"], ensure_ascii=False)
    assert "un smartphone" in sent and "current_criteria" in sent and "700" in sent


def test_clarification_ends_turn_and_is_not_repeated(claude, searches, assistant):
    queue, requests = claude
    question = plan(question="Budget ?", options=["300 €", "600 €"])
    queue += [question, question, criteria(), answer(text="voilà")]
    state = ConversationState()
    first = assistant.respond("un smartphone", state)
    assert first.text == "Budget ?" and first.options == ["300 €", "600 €"] and not searches

    second = assistant.respond("peu importe", state)
    assert second.text == "voilà" and len(searches) == 1 and not second.options


def test_unknown_rank_is_sent_back_to_the_model(claude, searches, assistant):
    queue, requests = claude
    queue += [plan(favorite_rank=9), plan(answer="Ce produit n'existe pas.")]
    reply = assistant.respond("garde le 9", ConversationState())
    assert "no product #9" in json.dumps(requests[1]["messages"])
    assert reply.text == "Ce produit n'existe pas." and assistant.store.favorites() == []


def test_favorite_and_note_are_saved(claude, searches, assistant):
    queue, requests = claude
    queue += [plan(*SEARCH, favorite_rank=1, delivery_country="FR", note="préfère Samsung"),
              criteria(), answer(text="noté"), plan(answer="Avec plaisir.")]
    state = ConversationState()
    reply = assistant.respond("trouve et garde le premier", state)
    assert [p["offer_id"] for p in assistant.store.favorites()] == [reply.products[0]["offer_id"]]
    assert assistant.store.preferences() == {"country": "FR", "notes": ["préfère Samsung"]}
    # The country just remembered already applies to this search.
    assert searches == [("smartphone", "FR")]
    assert assistant.respond("merci", state).text == "Avec plaisir."
    assert "préfère Samsung" in json.dumps(requests[-1]["messages"], ensure_ascii=False)


@pytest.mark.parametrize("bad", ["Le #42 est parfait.", "Le #1 coûte 12,34 €."])
def test_invented_product_or_price_is_never_shown(claude, searches, assistant, bad):
    queue, requests = claude
    queue += [plan(*SEARCH), criteria(), answer(text=bad), answer(text=bad)]
    reply = assistant.respond("smartphone 700 euros", ConversationState())
    assert reply.products and reply.text and bad not in reply.text and len(requests) == 4


def test_plain_text_instead_of_a_tool_call_is_retried(claude, searches, assistant):
    queue, _ = claude
    queue += [{"content": [{"type": "text", "text": "Bonjour"}], "stop_reason": "end_turn"},
              plan(answer="Bonjour !")]
    assert assistant.respond("bonjour", ConversationState()).text == "Bonjour !"


def test_refusal_gives_a_polite_answer(claude, searches, assistant):
    queue, _ = claude
    queue += [{"content": [], "stop_reason": "refusal"}]
    reply = assistant.respond("...", ConversationState())
    assert reply.text and not reply.products and not searches and reply.offline_reason is None


@pytest.mark.parametrize(("status", "reason"), [(401, "auth"), (429, "rate_limit"), (500, "api_error")])
@pytest.mark.parametrize("step", [0, 1, 2])
def test_api_failure_at_any_step_falls_back_to_keywords(claude, searches, assistant, status, reason, step):
    queue, requests = claude
    queue += [plan(*SEARCH), criteria()][:step] + [status]
    reply = assistant.respond("smartphone max 700 euros", ConversationState())
    assert reply.offline_reason == reason and reply.products and reply.text
    # After a failure, no other call is attempted in the same turn.
    assert len(requests) == step + 1


# ── Keyword mode ────────────────────────────────────────────────────────

def test_offline_asks_budget_once_then_searches(searches, assistant):
    state = ConversationState()
    first = assistant.respond("un smartphone", state)
    assert first.options and not searches
    second = assistant.respond("Peu importe", state)
    assert second.products and searches == [("smartphone", "BE")]


def test_offline_budget_answer_is_used(searches, assistant):
    state = ConversationState()
    assistant.respond("un smartphone", state)
    assistant.respond("400", state)
    assert state.request.hard_constraints.max_budget == 400


def test_offline_follow_ups_refine_the_search(searches, assistant):
    state = ConversationState()
    first = assistant.respond("smartphone max 900 euros", state)
    reference = first.products[0]["total_price"]
    cheaper = assistant.respond("moins cher", state)
    assert all(p["total_price"] < reference for p in cheaper.products)

    state = ConversationState()
    assistant.respond("smartphone max 900 euros", state)
    samsung = assistant.respond("plutôt Samsung", state)
    assert {p["brand"] for p in samsung.products} == {"Samsung"}
    assert state.request.hard_constraints.max_budget == 900
    assert searches[-1][0] == "smartphone Samsung"


def test_offline_already_cheapest_does_not_search_again(searches, assistant):
    state = ConversationState()
    assistant.respond("smartphone max 200 euros", state)
    reply = assistant.respond("moins cher", state)
    assert reply.text and not reply.products and len(searches) == 1


def test_empty_search_keeps_the_products_on_screen(searches, assistant):
    state = ConversationState()
    assistant.respond("smartphone max 900 euros", state)
    shown = state.result
    assert not assistant.respond("max 5 euros", state).products
    assert state.result is shown and state.request.hard_constraints.max_budget == 900


def test_offline_compare_and_bad_rank(searches, assistant):
    state = ConversationState()
    assistant.respond("smartphone max 900 euros", state)
    assert [p["rank"] for p in assistant.respond("compare le 1 et le 3", state).comparison] == [1, 3]
    assert not assistant.respond("compare le 1 et le 42", state).comparison


def test_details_are_fetched_once(searches, assistant, monkeypatch):
    calls = []
    monkeypatch.setattr(research_product, "fetch_product_page",
                        lambda token: calls.append(token) or {"images": [], "stores": []})
    state = ConversationState()
    products = assistant.respond("smartphone max 900 euros", state).products
    rank = next(p["rank"] for p in products if p["offer_id"] == "GS-a")
    for _ in range(2):
        assert assistant.respond(f"détails du {rank}", state).details_for["offer_id"] == "GS-a"
    assert calls == ["tok-a"]
