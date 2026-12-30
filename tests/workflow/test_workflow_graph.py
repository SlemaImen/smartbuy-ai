"""What LangGraph adds: parallel searches, the widening loop, human validation and resuming."""

import threading

import pytest

from qavyn.ai.orchestration import graph
from qavyn.ai.orchestration.orchestrator import Orchestrator
from qavyn.application.services.request_analyzer import RequestAnalyzer
from qavyn.application.services.search_strategy import plan_searches
from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.use_cases import search_products
from qavyn.application.workflows.shopping_workflow import run_pipeline
from qavyn.infrastructure.external.serpapi.google_shopping import GoogleShoppingSearch, google_shopping_result_to_product
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from tests.fakes import OFFERS


def live(*offers):
    return GoogleShoppingSearch([google_shopping_result_to_product(o, "BE") for o in offers], "live")


def offer(name, price, seller):
    return {"product_id": f"{name}-{seller}", "title": name, "extracted_price": price, "source": seller}


EMPTY = GoogleShoppingSearch([], "no_results", "Nothing")
FAILED = GoogleShoppingSearch([], "error", "Network")


@pytest.fixture
def shop(monkeypatch):
    """`shop.answer` decides what each search returns; `shop.calls` lists the paid searches."""
    class Shop:
        calls: list[str] = []
        answer = staticmethod(lambda terms: live(*OFFERS))

    shop = Shop()
    shop.calls = []

    def search(terms, country="BE"):
        shop.calls.append(terms)
        return shop.answer(terms)

    monkeypatch.setattr(search_products, "search_google_shopping", search)
    return shop


@pytest.fixture
def assistant():
    return ShoppingAssistant(MemoryStore())


# ── Parallel searches ───────────────────────────────────────────────────

def test_named_shops_are_searched_at_the_same_time(shop, assistant):
    together = threading.Barrier(2, timeout=5)  # breaks unless both searches are running

    def answer(terms):
        together.wait()
        seller = "Fnac" if "Fnac" in terms else "Amazon.fr"
        return live(offer("Samsung Galaxy A55", 300 if seller == "Fnac" else 280, seller),
                    offer("Google Pixel 9", 350, seller), offer("Samsung Galaxy A55", 100, "Unknown shop"))

    shop.answer = answer
    reply = assistant.respond("smartphone chez Fnac et Amazon max 400 euros", ConversationState())
    assert sorted(shop.calls) == ["smartphone Amazon", "smartphone Fnac"]
    # The same phone is kept once, at the best price among the requested shops.
    assert sorted(p["total_price"] for p in reply.products) == [280, 350]
    assert reply.result["rejected"][0]["reasons"][0].startswith("Seller mismatch")
    report = next(r for r in reply.reports if r.agent == "search_agent")
    assert {(s["label"], s["found"]) for s in report.data["searches"]} == {("Amazon", 3), ("Fnac", 3)}


@pytest.mark.parametrize(("query", "terms"), [
    ("smartphone max 400 euros", ["smartphone"]),
    ("casque Sony ou Bose", ["casque ou Sony", "casque ou Bose"]),
    ("smartphone Samsung chez Fnac, Darty, Amazon et eBay", ["smartphone samsung Amazon", "smartphone samsung Fnac", "smartphone samsung Darty"]),
    ("laptop, pas chez Amazon", ["laptop"]),
])
def test_number_of_searches_is_limited(query, terms):
    assert [s.terms for s in plan_searches(RequestAnalyzer().analyze_offline(query))] == terms


def test_one_failing_shop_does_not_lose_the_others(shop, assistant):
    shop.answer = lambda terms: FAILED if "Fnac" in terms else live(offer("Google Pixel 9", 350, "Amazon"))
    reply = assistant.respond("smartphone chez Fnac et Amazon max 400 euros", ConversationState())
    assert len(reply.products) == 1 and reply.pause is None and reply.text.startswith("Fnac n'a pas répondu")


# ── Automatic widening ──────────────────────────────────────────────────

def test_empty_search_is_widened_once(shop, assistant):
    shop.answer = lambda terms: live(*OFFERS) if len(terms.split()) <= 2 else EMPTY
    reply = assistant.respond("smartphone samsung violet pliable max 900 euros", ConversationState())
    assert shop.calls == ["smartphone samsung violet pliable", "smartphone samsung"]
    assert reply.products and "« smartphone samsung »" in reply.text
    assert run_pipeline("smartphone samsung violet pliable max 900 euros")["remarks"]

    shop.calls.clear()
    shop.answer = lambda terms: EMPTY
    assert not assistant.respond("smartphone samsung violet pliable max 900 euros", ConversationState()).products
    assert len(shop.calls) == 2


# ── Human validation ────────────────────────────────────────────────────

def test_budget_is_raised_only_with_the_persons_agreement(shop, assistant):
    state = ConversationState()
    reply = assistant.respond("smartphone max 150 euros", state)
    assert reply.pause.kind == "validation" and "180 EUR" in reply.text and not reply.products
    assert len(reply.options) == 2 and state.result is None

    reply = assistant.respond(reply.options[0], state)
    assert [p["total_price"] for p in reply.products] == [180]
    assert state.request.hard_constraints.max_budget == 180 and "180 EUR" in reply.text
    assert len(shop.calls) == 1 and state.thread is None  # the offers were not searched again


@pytest.mark.parametrize("answer", ["non", "Non, je garde mes critères"])
def test_refusal_keeps_the_criteria(shop, assistant, answer):
    state = ConversationState()
    assistant.respond("smartphone max 150 euros", state)
    reply = assistant.respond(answer, state)
    assert not reply.products and reply.text and reply.pause is None
    assert state.request.hard_constraints.max_budget == 150 and len(shop.calls) == 1


def test_another_message_instead_of_yes_or_no_is_understood(shop, assistant):
    state = ConversationState()
    assistant.respond("smartphone max 150 euros", state)
    reply = assistant.respond("oui mais plutôt Samsung, max 400 euros", state)
    assert {p["brand"] for p in reply.products} == {"Samsung"} and len(shop.calls) == 2


@pytest.mark.parametrize(("query", "criterion"), [
    ("smartphone 64 Go RAM max 900 euros", "min_ram_gb"), ("smartphone 2 To stockage max 900 euros", "min_storage_gb"),
    ("smartphone d'occasion max 900 euros", "condition"), ("smartphone Nokia max 900 euros", "brands"),
    ("smartphone chez Darty max 900 euros", "stores"),
])
def test_each_criterion_can_be_relaxed(shop, assistant, query, criterion):
    shop.answer = lambda terms: live(*OFFERS[:2])  # both state their memory and storage
    state = ConversationState()
    assert assistant.respond(query, state).pause.kind == "validation"
    reply = assistant.respond("oui", state)
    assert reply.products and reply.result["remarks"][0]["key"] == f"relax_done_{criterion}"


def test_unreasonable_change_is_not_proposed(shop, assistant):
    assert assistant.respond("smartphone max 5 euros", ConversationState()).pause is None
    # The search page has nobody to answer.
    assert run_pipeline("smartphone max 150 euros")["recommendations"] == []


# ── Resuming ────────────────────────────────────────────────────────────

def test_failed_search_can_be_retried_without_repeating_the_request(shop, assistant):
    shop.answer = lambda terms: FAILED
    state = ConversationState()
    reply = assistant.respond("smartphone max 900 euros", state)
    assert reply.pause.kind == "failed" and reply.options and state.thread
    shop.answer = lambda terms: live(*OFFERS)
    reply = assistant.respond(reply.options[0], state)
    assert len(reply.products) == 3 and state.request.hard_constraints.max_budget == 900
    assert state.thread is None and Orchestrator(assistant.store).unfinished() is None


class AppClosed(BaseException):
    """Like the exception Streamlit raises when the page is left while the agents work."""


def test_stopped_turn_resumes_after_a_restart_without_paying_again(shop):
    def close_after_search(event):
        if event.agent == "evaluation_agent":
            raise AppClosed

    state = ConversationState()
    with pytest.raises(AppClosed):
        ShoppingAssistant(MemoryStore(), close_after_search).respond("smartphone max 900 euros", state)
    assert state.interrupted and len(shop.calls) == 1

    # A new session knows nothing but what is on disk.
    restarted, fresh = ShoppingAssistant(MemoryStore()), ConversationState()
    saved = restarted.unfinished()
    assert saved.context.query == "smartphone max 900 euros" and saved.pause is None
    restarted.restore(saved, fresh)
    reply = restarted.resume(fresh)
    assert len(reply.products) == 3 and len(shop.calls) == 1
    assert fresh.messages[0]["text"] == "smartphone max 900 euros" and restarted.unfinished() is None


def test_question_can_be_answered_after_a_restart(shop, assistant):
    assistant.respond("un smartphone", ConversationState())
    restarted, state = ShoppingAssistant(MemoryStore()), ConversationState()
    restarted.restore(restarted.unfinished(), state)
    assert state.pause.kind == "question"
    reply = restarted.respond("400", state)
    assert reply.products and state.request.category == "smartphone"
    assert state.request.hard_constraints.max_budget == 400


def test_given_up_or_erased_turns_are_not_kept(shop, assistant):
    state = ConversationState()
    assistant.respond("un smartphone", state)
    assistant.drop(state)
    assert assistant.unfinished() is None and state.thread is None
    assistant.respond("un smartphone", state)
    assistant.store.clear_all()
    assert assistant.unfinished() is None
    # The answer still works: the conversation remembers what it asked.
    assert assistant.respond("400", state).products


def test_saved_state_is_plain_json(shop):
    import json
    from qavyn.application.dto.shopping_context import ShoppingContext
    context = ShoppingContext(query="x", request=RequestAnalyzer().analyze_offline("smartphone max 900 euros"))
    copy = ShoppingContext.model_validate(json.loads(json.dumps(graph.new_state(context)["context"])))
    # Which criteria were given must survive, or saved preferences would be ignored.
    assert copy.request.model_fields_set == context.request.model_fields_set and "preferences" not in copy.request.model_fields_set
