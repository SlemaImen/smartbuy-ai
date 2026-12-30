"""Request parsing, saved preferences, missing data, product pages and memory."""

import pytest

from qavyn.application.services.request_analyzer import RequestAnalyzer
from qavyn.application.use_cases import search_products
from qavyn.application.workflows import shopping_workflow
from qavyn.application.workflows.shopping_workflow import apply_preferences
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from qavyn.infrastructure.external.serpapi import google_shopping as serpapi
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from tests.fakes import OFFERS, fake_search

analyze = RequestAnalyzer().analyze_offline


@pytest.mark.parametrize(("query", "category", "budget"), [
    ("Smartphone pas cher, max 400 euros", "smartphone", 400),
    ("Günstiges Handy, max 400 EUR", "smartphone", 400),
    ("هاتف ذكي رخيص، أقصى 400 يورو", "smartphone", 400),
    ("laptop under 1,200 EUR", "laptop", 1200),
    ("ordinateur portable, budget maximal de 1 000 €", "laptop", 1000),
    ("casque bluetooth moins de 79,99 €", "headphones", 79.99),
    ("Galaxy S24 400 euros", "other", 400),
    ("aspirateur sans fil", "other", None),
])
def test_category_and_budget(query, category, budget):
    request = analyze(query)
    assert (request.category, request.hard_constraints.max_budget) == (category, budget)


def test_sizes_brands_and_search_terms():
    request = analyze("PC portable 16 Go RAM SSD 1To, pas de Dell, livraison France, max 900 euros")
    limits = request.hard_constraints
    assert (limits.min_ram_gb, limits.min_storage_gb, limits.delivery_country) == (16, 1024, "FR")
    assert request.excluded_brands == ["Dell"] and request.brands == []
    assert not {"dell", "900", "france", "laptop"} & set(request.search_terms.split())


@pytest.mark.parametrize(("title", "ram", "storage"), [
    ("HP 15 16 Go RAM 1 To SSD", 16, 1024),
    ("Galaxy A53 5G | 8 GB | 256 GB", 8, 256),
    ("Lenovo IdeaPad 16GB RAM", 16, None),
    ("Galaxy A14 5G 64 Go", None, 64),
    ("Case fits 5 to 7 inch", None, None),
])
def test_specs_from_title(title, ram, storage):
    specs = serpapi._extract_specs(title)
    assert (specs.get("ram_gb"), specs.get("storage_gb")) == (ram, storage)


def test_second_hand_offers_are_not_presented_as_new():
    product = serpapi.google_shopping_result_to_product(OFFERS[2])
    assert product.condition == "refurbished"


def test_saved_preferences_apply_and_the_message_wins():
    saved = {"country": "DE", "w_price": 1.0, "w_performance": 0, "w_reviews": 0, "w_battery": 0, "w_warranty": 0}
    merged = apply_preferences(analyze("smartphone"), saved)
    assert merged.hard_constraints.delivery_country == "DE"
    assert merged.preferences.priority_price == 1.0
    assert apply_preferences(analyze("smartphone France"), saved).hard_constraints.delivery_country == "FR"


def test_stressed_priority_weighs_more():
    plain = apply_preferences(CustomerRequest(raw_query="x"), None).preferences
    boosted = apply_preferences(CustomerRequest(raw_query="x", priorities=["battery"]), None).preferences
    assert boosted.priority_battery > plain.priority_battery


def test_preferences_reach_the_search(monkeypatch):
    calls = []
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search(calls))
    shopping_workflow.run_pipeline("smartphone", preferences={"country": "NL"})
    assert calls == [("smartphone", "NL")]


def test_missing_data_is_neutral(monkeypatch):
    monkeypatch.setattr(search_products, "search_google_shopping", fake_search())
    products = shopping_workflow.run_pipeline("smartphone")["recommendations"]
    assert all({"battery", "warranty"} <= set(p["unknown_criteria"]) for p in products)
    no_reviews = next(p for p in products if p["offer_id"] == "GS-c")
    assert "reviews" in no_reviews["unknown_criteria"] and no_reviews["breakdown"]["reviews"] == 0
    assert no_reviews["score"] < 100


def test_product_page_is_parsed_and_sellers_sorted(monkeypatch):
    monkeypatch.setattr(serpapi, "_serpapi_get", lambda params: {"product_results": {
        "thumbnails": ["https://x/1.jpg"], "rating": 4.3,
        "stores": [
            {"name": "B", "extracted_price": 90, "shipping_extracted": 20, "extracted_total": 110},
            {"name": "A", "extracted_price": 100, "extracted_total": 100},
            {"name": "no price"},
        ],
        "about_the_product": {"features": [{"title": "Taille d&#39;écran", "value": "6,1"}]},
        "user_reviews": [{"title": "Bien", "text": "ok", "rating": 5}],
    }})
    page = serpapi.fetch_product_page("tok")
    assert [s["name"] for s in page["stores"]] == ["A", "B"]
    assert page["features"][0]["title"] == "Taille d'écran"


def test_memory_survives_reopening_and_can_be_erased(tmp_path):
    path = tmp_path / "m.db"
    store = MemoryStore(path)
    store.add_favorite({"offer_id": "1", "name": "Écran"})
    store.add_search("écran", {"total_found": 1})
    store.set_preferences({"country": "FR"})

    reopened = MemoryStore(path)
    assert reopened.favorites()[0]["name"] == "Écran"
    assert reopened.history()[0]["query"] == "écran"
    assert reopened.preferences() == {"country": "FR"}
    reopened.remove_favorite("1")
    assert reopened.favorite_ids() == set()
    reopened.clear_all()
    assert not reopened.history() and not reopened.preferences()
