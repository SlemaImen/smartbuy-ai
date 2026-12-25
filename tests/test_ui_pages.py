"""Every page must load without error in every language."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.fakes import fake_search
from graph import shopping_workflow
from tools.memory_store import MemoryStore
from ui.components import card_html, plain, safe_url
from ui.translations import LANGUAGES, T, t

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["ui/streamlit_app.py", *(f"ui/pages/{p.name}" for p in sorted((ROOT / "ui/pages").glob("*.py")))]


@pytest.fixture(autouse=True)
def offers(monkeypatch):
    monkeypatch.setattr(shopping_workflow, "search_google_shopping", fake_search())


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
    app = AppTest.from_file(str(ROOT / page), default_timeout=20)
    app.session_state["current_result"] = result
    app.run()
    assert not app.exception


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_conversation_in_each_language(lang):
    MemoryStore().set_preferences({"lang": lang})
    app = AppTest.from_file(str(ROOT / "ui/pages/1_Assistant_AI.py"), default_timeout=20).run()
    app.chat_input[0].set_value("smartphone").run()
    assert not app.exception
    assert t("ask_budget", lang) in [m.value for m in app.markdown]

    next(b for b in app.button if b.label == "1000 €").click().run()
    assert not app.exception
    assert any("product-img" in m.value for m in app.markdown)

    for label in ("sug_cheaper", "sug_reviews", "sug_compare"):
        next(b for b in app.button if b.label == t(label, lang)).click().run()
        assert not app.exception


def test_preferences_are_saved_and_erased():
    app = AppTest.from_file(str(ROOT / "ui/pages/3_Preferences.py"), default_timeout=20).run()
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
    html = card_html(product, "fr")
    assert "<script>" not in html and "<b>shop" not in html and "javascript:" not in html
    assert '" onload="' not in html
    assert safe_url("https://shop.example/x") and safe_url("javascript:x") is None
    assert plain("[a](b)") == r"\[a\]\(b\)"
