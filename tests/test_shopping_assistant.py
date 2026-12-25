"""Dialogue tests. Claude is simulated at HTTP level, so the real SDK builds each request."""

import json

import anthropic
import httpx2
import pytest

from agents import product_research_agent
from agents.shopping_assistant import MAX_TURNS, ConversationState, ShoppingAssistant
from graph import shopping_workflow
from tests.fakes import fake_search
from tools import llm_client
from tools.memory_store import MemoryStore

CRITERIA = {
    "search_terms": "smartphone", "category": "smartphone", "max_budget": 700, "min_ram_gb": None,
    "min_storage_gb": None, "storage_type": None, "condition": None, "delivery_country": None,
    "use_case": None, "brands": [], "excluded_brands": [], "priorities": [],
}


def say(text, stop="end_turn"):
    return {"content": [{"type": "text", "text": text}], "stop_reason": stop}


def call(name, **args):
    return {
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "tool_use", "id": f"toolu_{name}", "name": name, "input": args},
        ],
        "stop_reason": "tool_use",
    }


@pytest.fixture
def searches(monkeypatch):
    calls = []
    monkeypatch.setattr(shopping_workflow, "search_google_shopping", fake_search(calls))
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


def last_tool_result(request):
    return request["messages"][-1]["content"][0]


def test_search_then_answer(claude, searches, assistant):
    queue, requests = claude
    queue += [call("search_products", **CRITERIA), say("Je prends le #1.")]
    state = ConversationState()
    reply = assistant.respond("un smartphone à 700 euros max", state)

    assert reply.text == "Je prends le #1."
    assert [p["offer_id"] for p in reply.products] and all(p["total_price"] <= 700 for p in reply.products)
    assert len(searches) == 1
    assert requests[0]["fallbacks"] == "default" and all(t["strict"] for t in requests[0]["tools"])
    # The assistant turn goes back unchanged, thinking signature included.
    assert requests[1]["messages"][1]["content"][0]["signature"] == "sig"
    assert json.loads(last_tool_result(requests[1])["content"])["total_eligible"] == len(reply.products)


def test_history_is_append_only_across_turns(claude, searches, assistant):
    queue, requests = claude
    queue += [call("search_products", **CRITERIA), say("ok"),
              call("search_products", **{**CRITERIA, "max_budget": 200}), say("moins cher")]
    state = ConversationState()
    assistant.respond("un smartphone", state)
    reply = assistant.respond("moins cher", state)
    assert all(p["total_price"] <= 200 for p in reply.products)
    for earlier, later in zip(requests, requests[1:]):
        assert later["messages"][:len(earlier["messages"])] == earlier["messages"]
        assert later["system"] == earlier["system"]


def test_clarification_ends_turn_and_is_not_repeated(claude, searches, assistant):
    queue, requests = claude
    question = call("ask_clarification", question="Budget ?", options=["300 €", "600 €"])
    queue += [question, question, call("search_products", **CRITERIA), say("voilà")]
    state = ConversationState()
    first = assistant.respond("un smartphone", state)
    assert first.text == "Budget ?" and first.options == ["300 €", "600 €"] and not searches

    second = assistant.respond("peu importe", state)
    assert last_tool_result(requests[2])["is_error"] is True
    assert second.text == "voilà" and len(searches) == 1


def test_tool_error_goes_back_to_claude(claude, searches, assistant):
    queue, requests = claude
    queue += [call("save_favorite", rank=9), say("Ce produit n'existe pas.")]
    reply = assistant.respond("garde le 9", ConversationState())
    assert last_tool_result(requests[1])["is_error"] is True
    assert reply.text and assistant.store.favorites() == []


def test_favorite_and_note_are_saved(claude, searches, assistant):
    queue, requests = claude
    queue += [call("search_products", **CRITERIA), call("save_favorite", rank=1),
              call("remember_preference", delivery_country="FR", note="préfère Samsung"), say("noté"), say("ok")]
    state = ConversationState()
    assistant.respond("trouve et garde le premier", state)
    assert len(assistant.store.favorites()) == 1
    assert assistant.store.preferences() == {"country": "FR", "notes": ["préfère Samsung"]}
    assistant.respond("merci", state)
    assert "préfère Samsung" in requests[-1]["messages"][-1]["content"][0]["text"]


def test_turn_limit(claude, searches, assistant):
    queue, requests = claude
    queue += [call("search_products", **CRITERIA)] * (MAX_TURNS + 2)
    reply = assistant.respond("smartphone", ConversationState())
    assert len(requests) == MAX_TURNS and reply.products and reply.text


def test_refusal_leaves_a_usable_history(claude, searches, assistant):
    queue, _ = claude
    queue += [say("", stop="refusal")]
    state = ConversationState()
    reply = assistant.respond("...", state)
    assert reply.text and state.messages == []


@pytest.mark.parametrize(("status", "reason"), [(401, "auth"), (429, "rate_limit"), (500, "api_error")])
def test_api_failure_falls_back_to_keywords(claude, searches, assistant, status, reason):
    queue, _ = claude
    queue += [status]
    state = ConversationState()
    reply = assistant.respond("smartphone max 700 euros", state)
    assert reply.offline_reason == reason and reply.products and state.messages == []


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
    monkeypatch.setattr(product_research_agent, "fetch_product_page",
                        lambda token: calls.append(token) or {"images": [], "stores": []})
    state = ConversationState()
    products = assistant.respond("smartphone max 900 euros", state).products
    rank = next(p["rank"] for p in products if p["offer_id"] == "GS-a")
    for _ in range(2):
        assert assistant.respond(f"détails du {rank}", state).details_for["offer_id"] == "GS-a"
    assert calls == ["tok-a"]
