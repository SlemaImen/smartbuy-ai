"""Trust, price history, optional score and the pages that show them."""

import json
import time

import pytest

from config.translations import LANGUAGES, t
from models.customer_request import CustomerRequest
from orchestration import shopping_workflow
from orchestration.orchestrator import Orchestrator
from orchestration.shopping_assistant import ConversationState, ShoppingAssistant
from services import product_research_agent, product_search
from services.price_analysis import analyze_prices
from services.product_comparison import highlights
from services.trust_analysis import assess_trust, is_in_stock
from tests.fakes import fake_search
from tests.test_ui_pages import open_page, press, shown
from tools import serpapi_google_shopping
from tools.memory_store import MemoryStore
from ui.components import card_html
from ui.explanations import best_use

RAW_PAGE = {"product_results": {
    "title": "Galaxy", "rating": 4.5, "reviews": 900,
    "ratings": [{"stars": 5, "amount": 800}, {"stars": 1, "amount": 100}],
    "about_the_product": {"features": [{"title": "RAM", "value": "8 Go"}]},
    "stores": [
        {"name": "Shop A", "extracted_price": 280.0, "shipping": "Gratuit", "rating": 4.6, "reviews": 6017,
         "details_and_offers": ["En stock en ligne", "Livraison gratuite", "Retours jusqu'au 31 janv."]},
        {"name": "Other", "extracted_price": 310.0}, {"name": "Third", "extracted_price": 320.0},
    ],
}}


@pytest.fixture(autouse=True)
def calls(monkeypatch):
    paid = []

    def get(params):
        paid.append(params)
        return RAW_PAGE

    monkeypatch.setattr(product_search, "search_google_shopping", fake_search())
    monkeypatch.setattr(serpapi_google_shopping, "_serpapi_get", get)
    return paid


def result(**preferences):
    found = shopping_workflow.run_pipeline("smartphone max 900 euros", preferences=preferences)
    return json.loads(json.dumps(found, default=str))


def shop_a(found):
    return next(p for p in found["recommendations"] if p["seller_name"] == "Shop A")


def page():
    return product_research_agent.fetch_product_page("tok")


# ── Trust ───────────────────────────────────────────────────────────────

def test_facts_come_from_the_source_and_gaps_are_listed():
    trust = assess_trust(shop_a(result()), page())
    assert trust.seller_rating == 4.6 and trust.rating_counts == {5: 800, 1: 100}
    assert trust.facts["availability"] == "En stock en ligne" and "31 janv" in trust.facts["returns"]
    assert trust.missing == ["warranty"] and trust.level == "good"
    assert page()["stores"][0]["shipping"] == 0


def test_low_price_is_a_point_to_check_never_a_fraud():
    cheap = shop_a(result()) | {"total_price": 90.0, "shipping_cost": None}
    trust = assess_trust(cheap, page())
    assert trust.level == "caution" and [s.key for s in trust.signals if s.level == "caution"] == ["price_low"]
    for lang in LANGUAGES.values():
        text = t("trust_price_low", lang, median="310.00").lower()
        assert not any(word in text for word in ("fraud", "arnaque", "scam", "betrug", "احتيال"))


def test_unknown_seller_gives_no_opinion():
    trust = assess_trust(shop_a(result()) | {"seller_name": "Nowhere"}, {"stores": [], "features": []})
    assert trust.level == "insufficient" and not trust.signals and "seller_rating" in trust.missing
    assert not is_in_stock({"seller_name": "S"}, {"stores": [{"name": "S", "offers": ["Rupture de stock"]}]})


# ── Prices ──────────────────────────────────────────────────────────────

def points(*prices, step=5):
    return [{"date": f"2026-01-{1 + i * step:02d}T10:00:00", "price": p} for i, p in enumerate(prices)]


def test_prices_are_only_judged_with_enough_records():
    assert analyze_prices("x", []).observations == 0
    assert analyze_prices("x", points(100, 80)).verdict == "insufficient"
    assert analyze_prices("x", points(100, 90, 80, step=1)).verdict == "insufficient"
    assert [analyze_prices("x", points(*p)).verdict for p in ((100, 90, 80), (80, 90, 100), (100, 80, 90), (100, 100, 101))] \
        == ["lowest", "highest", "between", "stable"]
    assert analyze_prices("x", points(100, 80), target=80).target_reached


def test_prices_seen_in_searches_are_kept_per_seller_and_erased(tmp_path):
    store, found = MemoryStore(), result()
    product = shop_a(found)
    store.add_search("smartphone", found)
    store.add_search("smartphone", found)  # the same record is not counted twice
    store.record_price(product["offer_id"], {"date": "2030-01-01T10:00:00", "price": 1.0, "seller": "Someone else"})
    assert [p["price"] for p in store.price_history(product["offer_id"], "Shop A")] == [300.0]
    store.add_favorite(product)
    store.set_target(product["offer_id"], 250.0)
    assert store.alerts() == []
    store.set_target(product["offer_id"], 300.0)
    assert len(store.alerts()) == 1
    store.clear_all()
    assert store.price_history(product["offer_id"]) == [] and store.target(product["offer_id"]) is None


def test_price_check_costs_one_request_and_is_recorded(calls):
    store, product, cache = MemoryStore(), shop_a(result()), {}
    store.add_favorite(product)
    response = shopping_workflow.analyze_product(product, "price_agent", store, cache)
    assert response.prices.observations == 1 and not calls
    time.sleep(1.1)  # records are dated to the second
    response = shopping_workflow.analyze_product(product, "price_agent", store, cache, refresh=True)
    assert len(calls) == 1 and response.prices.current == 280 and response.agents == ["price_agent"]
    assert [p["price"] for p in store.price_history(product["offer_id"], "Shop A")] == [300.0, 280.0]
    # The page just paid for also answers the trust agent.
    assert shopping_workflow.analyze_product(product, "trust_agent", store, cache).trust.level == "good"
    assert len(calls) == 1 and Orchestrator(store).unfinished() is None


# ── Score and highlights ────────────────────────────────────────────────

def test_smart_value_is_optional_and_transparent():
    classic, smart = result(), result(score_model="smart", brands=["Google"])
    assert all("smart" not in p for p in classic["recommendations"])
    best = smart["recommendations"][0]
    assert sum(best["smart"]["weights"].values()) == pytest.approx(1)
    assert best["smart"]["scores"]["trust"] is None and best["brand"] == "Google"
    assert [p["rank"] for p in smart["recommendations"]] == [1, 2, 3]
    assert t("sv_trust", "fr") in card_html(best, "fr") and "35%" in card_html(best, "fr")
    assert {p["offer_id"]: p["breakdown"] for p in smart["recommendations"]} \
        == {p["offer_id"]: p["breakdown"] for p in classic["recommendations"]}


def test_best_quality_needs_reviews_and_use_needs_data():
    products = result()["recommendations"]
    assert highlights(products).best_quality in [p["rank"] for p in products if p["review_count"]]
    assert best_use({"specs": {}}, "laptop", "fr") is None
    assert "16" in best_use({"specs": {"ram_gb": 16}}, "laptop", "fr")


# ── Preferences and conversation ────────────────────────────────────────

def test_usual_budget_replaces_the_question_and_is_announced():
    store = MemoryStore()
    store.set_preferences({"max_budget": 400.0})
    state = ConversationState()
    reply = ShoppingAssistant(store).respond("un smartphone", state)
    assert reply.products and all(p["total_price"] <= 400 for p in reply.products)
    assert t("remark_budget", "fr", value="400") in reply.text
    # The budget of the message wins.
    reply = ShoppingAssistant(store).respond("un smartphone max 900 euros", ConversationState())
    assert max(p["total_price"] for p in reply.products) == 650
    # And a choice made for one conversation wins over the saved one.
    reply = ShoppingAssistant(store).respond("un smartphone", ConversationState(defaults={"max_budget": None}))
    assert reply.pause and reply.pause.kind == "question"
    assert CustomerRequest(raw_query="x").hard_constraints.max_budget is None


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_seller_and_prices_in_the_conversation(lang, calls):
    MemoryStore().set_preferences({"lang": lang})
    app = open_page("views/1_Assistant_AI.py")
    app.chat_input[0].set_value("smartphone max 900 euros").run()
    assert not calls
    press(app, t("sug_trust", lang))
    assert not app.exception
    rank_one_has_page = app.session_state["chat_state"].result["recommendations"][0]["detail_token"]
    assert ("trust-block" in shown(app)) is bool(rank_one_has_page)
    app.chat_input[0].set_value({"fr": "historique des prix du 1", "en": "price history of 1",
                                 "ar": "تاريخ السعر 1", "de": "Preisverlauf von 1"}[lang]).run()
    assert not app.exception and "tiles" in shown(app)


# ── Pages ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_trust_price_and_advice_pages(lang, calls):
    store, found = MemoryStore(), result()
    store.set_preferences({"lang": lang})
    product = shop_a(found)
    store.add_favorite(product)
    app = open_page("views/6_Confiance.py", current_result=found, trust_product=product["offer_id"])
    app.button(key="trust_check").click().run()
    assert not app.exception and "trust-block" in shown(app) and len(calls) == 1
    app.switch_page("views/5_Recommandations.py").run()
    assert not app.exception and t("label_match", lang) in shown(app)
    app.switch_page("views/4_Suivi_des_prix.py").run()
    app.number_input(key=f"target_{product['offer_id']}").set_value(290.0).run()
    assert store.target(product["offer_id"]) == 290 and not store.alerts()
    time.sleep(1.1)  # records are dated to the second
    app.button(key="check_0").click().run()
    assert not app.exception and len(calls) == 2 and app.success and len(store.alerts()) == 1
    app = open_page("views/1_Assistant_AI.py")
    app.button(key="see_alerts").click().run()
    assert not app.exception and app.success


def test_results_can_be_filtered_without_searching_again():
    app = open_page("views/0_Decouvrir.py", current_result=result())
    app.multiselect(key="rf_seller").set_value(["Shop B"]).run()
    assert not app.exception and "Pixel" in shown(app) and "Galaxy A55" not in shown(app)
    app.slider(key="rf_price").set_value((180, 200)).run()
    assert not app.exception and app.info


def test_comparison_is_completed_on_request(calls):
    app = open_page("views/2_Comparaison.py", current_result=result())
    assert "En stock" not in shown(app) and not calls
    app.button(key="complete").click().run()
    assert not app.exception and "En stock en ligne" in shown(app) and len(calls) == 1


def test_new_preferences_are_saved():
    app = open_page("views/3_Preferences.py")
    app.radio[0].set_value("smart").run()
    app.multiselect[0].set_value(["Samsung"]).run()
    app.number_input[0].set_value(500.0).run()
    press(app, t("save", "fr"))
    saved = MemoryStore().preferences()
    assert not app.exception and saved["score_model"] == "smart" and saved["sv_match"] == 0.35
    assert saved["brands"] == ["Samsung"] and saved["max_budget"] == 500
