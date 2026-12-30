"""Public demo: visitors are separated, searches are limited, nothing real can be bought."""

import os
import time

import pytest

from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.use_cases.purchase_products import CheckoutManager
from qavyn.config.translations import LANGUAGES, t
from qavyn.domain.entities.order import CartItem, PurchaseRequest
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure import demo
from qavyn.infrastructure.external.llm import llm_client
from qavyn.infrastructure.external.serpapi import google_shopping as google
from qavyn.infrastructure.external.shopify.shopify_client import ShopifyClient
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from tests.e2e.test_ui_pages import PAGES, open_page, shown
from tests.fakes import OFFERS


@pytest.fixture
def paid(monkeypatch):
    """Requests that would have been paid."""
    calls = []

    class Answer:
        def raise_for_status(self):
            pass

        def json(self):
            return {"shopping_results": OFFERS}

    def get(url, params, timeout):
        calls.append(params)
        return Answer()
    monkeypatch.setattr(google.requests, "get", get)
    return calls


@pytest.fixture(autouse=True)
def public_demo(monkeypatch, tmp_path):
    monkeypatch.setenv("QAVYN_DEMO", "1")
    monkeypatch.setenv("QAVYN_DEMO_DIR", str(tmp_path / "demo"))
    monkeypatch.setenv("SERPAPI_API_KEY", "test")
    monkeypatch.setattr(demo, "_used", {})
    monkeypatch.setattr(demo, "_searches", {})
    demo.enter("tester")


def test_each_visitor_has_their_own_space(paid):
    first, second = open_page(), open_page()
    a, b = (PurchaseStore(app.session_state["store"].path) for app in (first, second))
    a.add({"offer_id": "a", "name": "Phone", "seller_name": "Shop", "total_price": 10.0})
    first.session_state["store"].set_preferences({"lang": "de"})
    assert a.path != b.path and len(a.cart()) == 1 and b.cart() == []
    assert "lang" not in second.session_state["store"].preferences()


def test_a_shared_database_is_refused():
    with pytest.raises(RuntimeError):
        MemoryStore()


def test_visitor_limit_then_other_visitors_continue(paid, monkeypatch):
    monkeypatch.setenv("QAVYN_DEMO_VISITOR_LIMIT", "2")
    assert [google.search_google_shopping(f"phone {i}").status for i in range(3)] == ["live", "live", "demo_limit"]
    demo.enter("someone else")
    assert google.search_google_shopping("phone 9").status == "live" and len(paid) == 3


def test_daily_limit_covers_everyone_and_every_kind_of_request(paid, monkeypatch):
    monkeypatch.setenv("QAVYN_DEMO_DAILY_LIMIT", "2")
    for visitor in ("a", "b"):
        demo.enter(visitor)
        google.fetch_product_page("token")
    demo.enter("c")
    assert google.search_google_shopping("phone").status == "demo_limit"
    with pytest.raises(google.SerpApiError):
        google.fetch_product_page("token")
    assert len(paid) == 2
    monkeypatch.setattr(demo, "_today", lambda: "2099-01-01")
    assert google.search_google_shopping("phone").status == "live"


def test_parallel_searches_count_for_the_visitor(paid, monkeypatch):
    monkeypatch.setenv("QAVYN_DEMO_VISITOR_LIMIT", "2")
    assistant = ShoppingAssistant(MemoryStore(demo.new_visitor()))
    assistant.respond("smartphone chez Fnac, Darty et Amazon, max 900 euros", ConversationState())
    assert demo._used == {"tester": 2} and len(paid) == 2


def test_repeated_search_is_free_and_keeps_its_date(paid, monkeypatch):
    first = google.search_google_shopping("Phone  X")
    seen = demo._searches["be|phone x"][0]
    monkeypatch.setattr(demo.time, "time", lambda: seen + 3000)
    again = google.search_google_shopping("phone x")
    assert len(paid) == 1 and again.products[0].collected_at.timestamp() == pytest.approx(seen)
    assert [p.offer_id for p in again.products] == [p.offer_id for p in first.products]
    monkeypatch.setattr(demo.time, "time", lambda: seen + 3700)
    google.search_google_shopping("phone x")
    assert len(paid) == 2


def test_only_the_sandbox_can_buy(monkeypatch):
    monkeypatch.setenv("SHOPIFY_STORE_DOMAIN", "demo.myshopify.com")
    assert ShopifyClient.from_env() is None
    manager = CheckoutManager(PurchaseStore(demo.new_visitor()))
    item = CartItem(offer_id="a", name="Phone", seller="Shop", url="https://shop.example/a", unit_price=10)
    with pytest.raises(PurchaseRefused):
        manager.prepare(PurchaseRequest(items=[item], sandbox=False, postal_code="1000"))
    assert manager.prepare(PurchaseRequest(items=[item], postal_code="1000")).mode == "sandbox"


def test_no_paid_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    with pytest.raises(llm_client.LLMUnavailable):
        llm_client.get_model()
    with pytest.raises(llm_client.LLMUnavailable):
        llm_client.create_message(messages=[])


def test_old_visitors_are_deleted_and_nothing_else(tmp_path):
    old, recent = demo.new_visitor(), demo.new_visitor()
    other = demo.folder() / "notes.db"
    for path in (old, recent, other):
        path.write_text("x")
    for path in (old, other):
        os.utime(path, (time.time() - 50 * 3600,) * 2)
    demo.new_visitor()
    assert not old.exists() and recent.exists() and other.exists()


def test_wrong_limit_falls_back_to_the_default(monkeypatch):
    monkeypatch.setenv("QAVYN_DEMO_VISITOR_LIMIT", "many")
    assert demo.visitor_limit() == demo.VISITOR_LIMIT


@pytest.mark.parametrize("page", PAGES)
def test_pages_say_it_is_a_demo(page):
    app = open_page(page)
    assert not app.exception and t("demo_title", "fr") in shown(app)
    assert "API_KEY" not in shown(app) + " ".join(c.value for c in app.caption)


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_limit_is_explained_in_the_chat(paid, monkeypatch, lang):
    monkeypatch.setenv("QAVYN_DEMO_VISITOR_LIMIT", "0")
    app = open_page("views/assistant.py")
    app.session_state["lang"] = lang
    app.run()  # the message field is rebuilt in the new language
    app.chat_input[0].set_value("smartphone max 900 euros").run()
    assert not app.exception and t("search_demo_limit", lang) in shown(app) and paid == []


def test_cart_offers_no_real_purchase(paid):
    app = open_page()
    PurchaseStore(app.session_state["store"].path).add(
        {"offer_id": "a", "name": "Phone", "seller_name": "Shop", "total_price": 10.0, "url": "https://shop.example/a"})
    app = app.switch_page("views/cart.py").run()
    assert not app.exception and app.radio(key="purchase_mode").options == [t("purchase_sandbox", "fr")]


def test_without_the_setting_nothing_changes(paid, monkeypatch):
    monkeypatch.setenv("QAVYN_DEMO", "0")
    monkeypatch.setenv("QAVYN_DEMO_DAILY_LIMIT", "0")
    google.search_google_shopping("phone")
    google.search_google_shopping("phone")
    assert len(paid) == 2 and t("demo_title", "fr") not in shown(open_page())
