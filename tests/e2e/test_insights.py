"""Trust, price history, optional score and the pages that show them."""

import json
import time

import pytest

from qavyn.domain.engines.smart_value import DEFAULT_SMART_WEIGHTS
from qavyn.ai.orchestration.orchestrator import Orchestrator
from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.use_cases import research_product
from qavyn.application.use_cases import search_products
from qavyn.application.workflows import shopping_workflow
from qavyn.config.translations import LANGUAGES, t
from qavyn.domain.services.comparison_service import highlights
from qavyn.domain.services.price_service import analyze_prices
from qavyn.domain.services.trust_service import assess_trust, is_in_stock
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from qavyn.infrastructure.external.serpapi import google_shopping
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.presentation.streamlit.components.explanations import best_use
from qavyn.presentation.streamlit.components.products import card_html
from tests.e2e.test_ui_pages import open_page, press, shown
from tests.fakes import fake_search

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

    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())
    monkeypatch.setattr(google_shopping, "_serpapi_get", get)
    return paid


def result(**preferences):
    found = shopping_workflow.run_pipeline("smartphone max 900 euros", preferences=preferences)
    return json.loads(json.dumps(found, default=str))


def shop_a(found):
    return next(p for p in found["recommendations"] if p["seller_name"] == "Shop A")


def page():
    return research_product.fetch_product_page("tok")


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
    assert t("sv_trust", "fr") in card_html(best, "fr") and f"{DEFAULT_SMART_WEIGHTS['match']:.0%}" in card_html(best, "fr")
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
    app = open_page("views/assistant.py")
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
    app = open_page("views/trust.py", current_result=found, trust_product=product["offer_id"])
    app.button(key="trust_check").click().run()
    assert not app.exception and "trust-block" in shown(app) and len(calls) == 1
    app.switch_page("views/recommendations.py").run()
    assert not app.exception and t("label_match", lang) in shown(app)
    app.switch_page("views/price_watch.py").run()
    app.number_input(key=f"target_{product['offer_id']}").set_value(290.0).run()
    assert store.target(product["offer_id"]) == 290 and not store.alerts()
    time.sleep(1.1)  # records are dated to the second
    app.button(key="check_0").click().run()
    assert not app.exception and len(calls) == 2 and app.success and len(store.alerts()) == 1
    app = open_page("views/assistant.py")
    app.button(key="see_alerts").click().run()
    assert not app.exception and app.success


def test_results_can_be_filtered_without_searching_again():
    app = open_page("views/discover.py", current_result=result())
    app.multiselect(key="rf_seller").set_value(["Shop B"]).run()
    assert not app.exception and "Pixel" in shown(app) and "Galaxy A55" not in shown(app)
    app.slider(key="rf_price").set_value((180, 200)).run()
    assert not app.exception and app.info


def test_comparison_is_completed_on_request(calls):
    app = open_page("views/comparison.py", current_result=result())
    assert "En stock" not in shown(app) and not calls
    app.button(key="complete").click().run()
    assert not app.exception and "En stock en ligne" in shown(app) and len(calls) == 1


def test_new_preferences_are_saved():
    app = open_page("views/preferences.py")
    app.radio[0].set_value("smart").run()
    app.multiselect[0].set_value(["Samsung"]).run()
    app.number_input[0].set_value(500.0).run()
    press(app, t("save", "fr"))
    saved = MemoryStore().preferences()
    assert not app.exception and saved["score_model"] == "smart" and saved["sv_match"] == DEFAULT_SMART_WEIGHTS["match"]
    assert saved["brands"] == ["Samsung"] and saved["max_budget"] == 500


def test_promotions_page_searches_marks_and_saves(monkeypatch):
    from qavyn.application.use_cases import find_promotions
    from qavyn.infrastructure.external.serpapi import google_shopping as google
    from tests.e2e.test_ui_pages import open_page

    offer = {"product_id": "1", "title": "JBL Live 780NC", "extracted_price": 99.0, "extracted_old_price": 149, "source": "Son"}
    offers, calls = [offer], []

    def search(query, country="BE", **kwargs):
        calls.append(kwargs)
        return google.GoogleShoppingSearch([google.google_shopping_result_to_product(o, country) for o in offers], "live")

    monkeypatch.setattr(find_promotions, "search_google_shopping", search)
    app = open_page("views/promotions.py")
    assert not calls  # opening the page never spends a request

    def run():
        app.text_input(key="promo_query").set_value("casque")
        next(b for b in app.button if b.label == t("promo_search", "fr")).click()
        app.run()
        assert not app.exception
        return " ".join(m.value for m in app.markdown)

    html = run()
    assert calls == [{"on_sale": True}] and "149.00 EUR" in html and t("promo_badge", "fr", percent=34) in html
    assert t("promo_is_new", "fr") + "</span>" not in html
    offers.append({**offer, "product_id": "2", "title": "Sony CH520", "extracted_price": 40.0, "extracted_old_price": 80})
    assert run().count(t("promo_is_new", "fr") + "</span>") == 1
    app.switch_page("views/dashboard.py").run()
    assert not app.exception and t("promo_new_title", "fr") in [s.value for s in app.subheader]


def test_card_names_the_seller_as_source_of_the_old_price():
    from qavyn.presentation.streamlit.components.products import old_price_html

    product = {"total_price": 99.0, "old_price": 149.0}
    html = old_price_html(product, "fr", [{"price": 95.0}, {"price": 99.0}])
    assert t("promo_old_price", "fr") in html and "149.00" in html and "95.00" in html
    assert old_price_html({"total_price": 99.0, "old_price": None}, "fr") == ""


def test_recommendations_come_back_from_the_last_saved_search():
    from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
    from tests.e2e.test_ui_pages import _result, open_page

    result = _result()
    MemoryStore().add_search("smartphone", result)
    app = open_page("views/recommendations.py")
    assert not app.exception and result["recommendations"][0]["name"] in " ".join(m.value for m in app.markdown)
