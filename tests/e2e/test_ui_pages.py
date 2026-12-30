"""Every page must load without error in every language."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from qavyn.application.services.auth_service import AuthService
from qavyn.application.services.request_analyzer import RequestAnalyzer
from qavyn.application.services.shopping_service import ConversationState, ShoppingAssistant
from qavyn.application.use_cases import search_products
from qavyn.application.workflows import shopping_workflow
from qavyn.config.translations import LANGUAGES, T, t
from qavyn.infrastructure import demo
from qavyn.infrastructure.external.llm import llm_client
from qavyn.infrastructure.external.serpapi.google_shopping import GoogleShoppingSearch
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.presentation.streamlit.components.explanations import explain
from qavyn.presentation.streamlit.components.products import card_html, comparison_html, plain, safe_url
from qavyn.presentation.streamlit.components.search import apply_filters, sort_products
from tests.fakes import fake_search

STREAMLIT = Path(__file__).resolve().parents[2] / "src/qavyn/presentation/streamlit"
# The account pages are tested in test_account_pages.py.
ACCOUNT_PAGES = {"landing.py", "login.py", "register.py", "verify.py", "recover.py", "profile.py", "admin.py"}
PAGES = [f"views/{p.name}" for p in sorted((STREAMLIT / "views").glob("*.py")) if p.name not in ACCOUNT_PAGES]


def sign_in(app, name="ada", role="user"):
    """Give the app the login session of an account, created if needed."""
    auth, address, password = AuthService(), f"{name}@example.com", "Correct-horse-9"
    user = auth.store.user_by_email(address) or auth.register(name.title(), address, password, password, True)
    auth.store.set_role(user.id, role)
    app.session_state["auth_session"] = auth.login(address, password)[0]
    return user


def open_page(page="views/discover.py", **session):
    """Open a page through the real entry point, as a signed-in person does (or a visitor of the demo)."""
    app = AppTest.from_file(str(STREAMLIT / "app.py"), default_timeout=20)
    if not demo.enabled():
        sign_in(app)
    for key, value in session.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return app.switch_page(page).run()


@pytest.fixture(autouse=True)
def offers(monkeypatch):
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())


def _result():
    result = shopping_workflow.run_pipeline("smartphone max 900 euros")
    return json.loads(json.dumps(result, default=str))


@pytest.mark.parametrize("lang", LANGUAGES.values())
@pytest.mark.parametrize("page", PAGES)
def test_page_loads_with_saved_data(page, lang):
    store, result = MemoryStore(), _result()
    store.set_preferences({"lang": lang})
    store.add_search("smartphone", result)
    store.add_favorite(result["recommendations"][0])
    app = open_page(page, current_result=result)
    assert not app.exception


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_conversation_in_each_language(lang):
    MemoryStore().set_preferences({"lang": lang})
    app = open_page("views/assistant.py")
    app.chat_input[0].set_value("smartphone").run()
    assert not app.exception
    assert t("ask_budget", lang) in [m.value for m in app.markdown]

    next(b for b in app.button if b.label == "1000 €").click().run()
    assert not app.exception
    assert any("product-img" in m.value for m in app.markdown)
    # The work of each agent stays readable after the answer.
    assert any('class="work"' in m.value and t("search_agent", lang) in m.value for m in app.markdown)

    for label in ("sug_cheaper", "sug_reviews", "sug_compare"):
        next(b for b in app.button if b.label == t(label, lang)).click().run()
        assert not app.exception


def test_preferences_are_saved_and_erased():
    app = open_page("views/preferences.py")
    next(b for b in app.selectbox if t("delivery_country", "fr") in b.label).set_value("DE").run()
    next(b for b in app.button if t("save", "fr") in b.label).click().run()
    assert MemoryStore().preferences()["country"] == "DE"
    app.checkbox[0].check().run()
    next(b for b in app.button if t("clear_memory", "fr") in b.label).click().run()
    assert "country" not in MemoryStore().preferences()


def test_all_texts_exist_in_all_languages():
    assert [k for k, v in T.items() if set(v) != set(LANGUAGES.values())] == []


def test_third_party_text_is_neutralized():
    product = _result()["recommendations"][0] | {
        "name": '<script>alert(1)</script>" onload="x', "image_url": "javascript:alert(1)",
        "seller_name": "<b>shop</b>",
    }
    html = card_html(product, "fr") + comparison_html([product, product], "fr")
    assert "<script>" not in html and "<b>shop" not in html and "javascript:" not in html
    assert '" onload="' not in html
    assert safe_url("https://shop.example/x") and safe_url("javascript:x") is None
    assert plain("[a](b)") == r"\[a\]\(b\)"


def _product(**changes):
    product = {
        "offer_id": "x", "rank": 2, "name": "X", "total_price": 100.0, "score": 60.0, "condition": "new",
        "review_score": 4.6, "review_count": 200, "unknown_criteria": ["battery", "warranty"],
        "breakdown": {"price": 90, "performance": 10, "reviews": 92, "battery": 0, "warranty": 0},
        "specs": {"ram_gb": 8, "storage_gb": 128},
    }
    return product | changes


def test_explanation_shows_strength_weakness_and_missing_data():
    assert [r.kind for r in explain(_product(), "fr")] == ["plus", "minus", "unknown"]
    # A criterion without data is never presented as a weakness.
    everything_unknown = _product(
        review_score=None, unknown_criteria=["performance", "reviews", "battery", "warranty"],
        breakdown=dict.fromkeys(("price", "performance", "reviews", "battery", "warranty"), 50),
    )
    assert [r.kind for r in explain(everything_unknown, "fr")] == ["plus", "unknown"]
    assert explain(_product(review_count=3), "en")[1].kind == "minus"


def test_comparison_highlights_only_real_differences():
    cheap, same_ram = _product(total_price=80.0), _product(score=70.0)
    html = comparison_html([cheap, same_ram], "en")
    assert '<td class="best">80.00 EUR' in html
    assert '<td class="best">8 GB' not in html
    assert "Not provided: " in html and "Battery" in html
    assert html.count('class="best"') == 2
    assert comparison_html([cheap, same_ram], "en", same_search=False).count('class="best"') == 1


def test_compare_selection_updates_navigation_and_is_limited():
    app = open_page("views/discover.py", current_result=_result())
    MemoryStore().add_favorite(_result()["recommendations"][0])
    app = open_page("views/price_watch.py")
    next(b for b in app.button if b.label == t("compare_add", "fr")).click().run()
    assert len(app.session_state["compare"]) == 1
    next(b for b in app.button if b.label == t("compare_added", "fr")).click().run()
    assert app.session_state["compare"] == {}


def test_every_page_can_be_opened_directly():
    # Streamlit bypasses the router on direct links when a "pages" folder sits next to it.
    assert not (STREAMLIT / "pages").exists()


def test_sorting_keeps_the_agents_ranks():
    products = _result()["recommendations"]
    ranks = {p["offer_id"]: p["rank"] for p in products}
    by_price = sort_products(products, "price_low")
    assert [p["total_price"] for p in by_price] == sorted(p["total_price"] for p in products)
    assert sort_products(products, "price_high") == by_price[::-1]
    assert sort_products(products, "rating")[-1]["review_score"] is None
    assert [p["rank"] for p in sort_products(by_price, "recommended")] == sorted(ranks.values())
    assert {p["offer_id"]: p["rank"] for p in by_price} == ranks


def test_filters_win_over_the_text():
    request = RequestAnalyzer().analyze_offline("smartphone max 900 euros, 8 Go RAM")
    filtered = apply_filters(request, {"max_budget": 400.0, "brands": ["Samsung"], "condition": None})
    assert filtered.hard_constraints.max_budget == 400
    assert filtered.hard_constraints.min_ram_gb == 8
    assert filtered.brands == ["Samsung"] and "Samsung" in filtered.search_terms


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_search_filter_and_sort_from_the_home_page(lang):
    MemoryStore().set_preferences({"lang": lang})
    app = open_page()
    app.text_input(key="search_query").set_value("smartphone")
    app.number_input(key="filter_max_budget").set_value(700.0)
    next(b for b in app.button if b.label == t("search_button", lang)).click().run()
    assert not app.exception
    products = app.session_state["current_result"]["recommendations"]
    assert products and all(p["total_price"] <= 700 for p in products)
    assert MemoryStore().history()[0]["query"] == "smartphone"
    app.selectbox(key="sort").set_value("price_low").run()
    assert not app.exception
    app.button(key="refine").click().run()
    assert not app.exception
    assert app.session_state["chat_state"].request.hard_constraints.max_budget == 700


def test_filters_survive_visiting_another_page():
    app = open_page()
    app.text_input(key="search_query").set_value("smartphone")
    app.selectbox(key="filter_condition").set_value("new")
    next(b for b in app.button if b.label == t("search_button", "fr")).click().run()
    app.switch_page("views/preferences.py").run()
    app.switch_page("views/discover.py").run()
    assert app.selectbox(key="filter_condition").value == "new"
    assert app.text_input(key="search_query").value == "smartphone"


def test_search_without_result_or_text():
    app = open_page()
    next(b for b in app.button if b.label == t("search_button", "fr")).click().run()
    assert app.warning and app.session_state["current_result"] is None
    app.text_input(key="search_query").set_value("smartphone max 5 euros")
    next(b for b in app.button if b.label == t("search_button", "fr")).click().run()
    assert not app.exception and app.session_state["current_result"]["recommendations"] == []


def test_comparison_page_starts_with_the_best_and_follows_the_selection():
    app = open_page("views/comparison.py", current_result=_result())
    pick = app.multiselect(key="compare_pick")
    assert len(pick.value) == 3 and any("compare-scroll" in m.value for m in app.markdown)
    app.multiselect(key="compare_pick").set_value(pick.value[:2]).run()
    assert not app.exception and len(app.session_state["compare"]) == 2
    app.multiselect(key="compare_pick").set_value([]).run()
    assert not app.exception and app.multiselect(key="compare_pick").value == []


def test_pages_without_data_show_an_empty_state():
    for page, title in (("views/comparison.py", "compare_empty"), ("views/price_watch.py", "favorites_empty")):
        app = open_page(page)
        assert any(t(title, "fr").replace("'", "&#x27;") in m.value for m in app.markdown)
        next(b for b in app.button if b.label == t("start_search", "fr")).click().run()
        assert not app.exception and app.text_input(key="search_query")


def test_favorites_show_when_the_price_was_recorded():
    MemoryStore().add_favorite(_result()["recommendations"][0])
    app = open_page("views/price_watch.py")
    date = MemoryStore().favorites()[0]["added_at"]
    assert any(t("favorite_price_note", "fr", date=date) in m.value for m in app.markdown)


def shown(app):
    return " ".join(m.value for m in app.markdown)


def press(app, label):
    return next(b for b in app.button if b.label == label).click().run()


def test_without_a_model_the_conversation_says_so(monkeypatch):
    def no_key():
        raise llm_client.LLMUnavailable("no_credentials")
    monkeypatch.setattr(llm_client, "get_client", no_key)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    app = open_page("views/assistant.py")
    assert not app.exception and app.chat_input and t("agent_hello", "fr") in shown(app)
    assert t("status_simple", "fr") in shown(app) and "site-footer" not in shown(app)


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_agent_asks_before_changing_a_criterion(lang):
    MemoryStore().set_preferences({"lang": lang})
    app = open_page("views/assistant.py")
    app.chat_input[0].set_value("smartphone max 150 euros").run()
    assert not app.exception and "180" in shown(app) and "product-img" not in shown(app)
    press(app, t("answer_yes", lang))
    assert not app.exception and "product-img" in shown(app)
    assert t("relax_done_max_budget", lang, value="180") in shown(app)


def test_failed_search_offers_a_retry(monkeypatch):
    failed = GoogleShoppingSearch([], "error", "Network")
    monkeypatch.setattr(search_products, "search_google_shopping", lambda terms, country: failed)
    app = open_page("views/assistant.py")
    app.chat_input[0].set_value("smartphone max 900 euros").run()
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())
    press(app, t("retry", "fr"))
    assert not app.exception and "product-img" in shown(app)


def test_unfinished_conversation_is_offered_to_the_next_session():
    app = open_page("views/assistant.py")
    app.chat_input[0].set_value("un smartphone").run()
    later = open_page("views/assistant.py")
    assert "un smartphone" in shown(later)
    press(later, t("resume", "fr"))
    assert t("ask_budget", "fr") in shown(later)
    press(later, "600 €")
    assert not later.exception and "product-img" in shown(later)
    # Finished: nothing is offered any more, except seeing the results again.
    last = open_page("views/assistant.py")
    assert not any(b.label == t("resume", "fr") for b in last.button)
    last.button(key="see_again_0").click().run()
    assert not last.exception and "product-img" in shown(last)


def test_stopped_turn_can_be_resumed_or_given_up(monkeypatch):
    class AppClosed(BaseException):
        pass

    def stop(event):
        if event.agent == "filtering_agent":
            raise AppClosed

    for button, products in (("resume", True), ("give_up", False)):
        state = ConversationState()
        with pytest.raises(AppClosed):
            ShoppingAssistant(MemoryStore(), stop).respond("smartphone max 900 euros", state)
        app = open_page("views/assistant.py", chat_state=state, chat_log=[{"role": "user", "text": "smartphone"}])
        assert t("was_stopped", "fr") in shown(app)
        press(app, t(button, "fr"))
        assert not app.exception and ("product-img" in shown(app)) is products
        assert t("was_stopped", "fr") not in shown(app)
