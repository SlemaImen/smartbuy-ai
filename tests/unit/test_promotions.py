"""Promotions: only what the seller announces, and what changed since the previous search."""

from qavyn.application.use_cases import find_promotions
from qavyn.domain.services.promotion_service import discount
from qavyn.infrastructure.external.serpapi import google_shopping
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore

RESULTS = [
    {"product_id": "1", "title": "JBL Tune 535BT", "extracted_price": 34.11, "extracted_old_price": 49, "source": "Fnac.be"},
    {"product_id": "2", "title": "JBL Tune 530BT", "extracted_price": 39.99, "source": "MediaMarkt"},
    {"product_id": "3", "title": "JBL Live 780NC", "extracted_price": 99.0, "extracted_old_price": 149, "source": "Son"},
    {"product_id": "4", "title": "Sony CH520", "extracted_price": 50.0, "extracted_old_price": 40, "source": "Shop"},
]


def _find(monkeypatch, results=RESULTS):
    sent = []
    monkeypatch.setattr(google_shopping, "_serpapi_get", lambda params: sent.append(params) or {"shopping_results": results})
    return find_promotions.find_promotions("casque", "BE"), sent


def test_only_real_reductions_are_kept_biggest_first(monkeypatch):
    search, sent = _find(monkeypatch)
    assert [(p["name"], discount(p)) for p in search.products] == [("JBL Live 780NC", 34), ("JBL Tune 535BT", 30)]
    assert search.checked == 4 and len(sent) == 1 and sent[0]["on_sale"] == "true"


def test_ordinary_search_is_not_filtered(monkeypatch):
    sent = []
    monkeypatch.setattr(google_shopping, "_serpapi_get", lambda params: sent.append(params) or {"shopping_results": RESULTS})
    products = google_shopping.search_google_shopping("casque").products
    assert "on_sale" not in sent[0] and [p.old_price for p in products] == [49, None, 149, None]


def test_dearer_promotion_of_the_same_product_is_dropped(monkeypatch):
    same = [{**RESULTS[2]}, {**RESULTS[2], "product_id": "5", "extracted_price": 89.0, "extracted_old_price": None, "source": "Other"}]
    assert _find(monkeypatch, same)[0].products == []


def test_new_promotions_are_those_missing_or_dearer_before(monkeypatch):
    store = MemoryStore()
    assert store.last_promotions() is None
    store.add_promotions("Casque", "BE", _find(monkeypatch, RESULTS[:1])[0].products)
    assert [p["is_new"] for p in store.last_promotions()["products"]] == [False]
    store.add_promotions("casque ", "BE", _find(monkeypatch)[0].products)
    assert {p["name"]: p["is_new"] for p in store.last_promotions()["products"]} == {"JBL Live 780NC": True, "JBL Tune 535BT": False}
    cheaper = [{**RESULTS[0], "extracted_price": 30.0}]
    store.add_promotions("casque", "BE", _find(monkeypatch, cheaper)[0].products)
    assert store.last_promotions()["products"][0]["is_new"]
    store.clear_all()
    assert store.last_promotions() is None


def test_shipping_does_not_count_in_the_discount():
    assert discount({"total_price": 60.0, "shipping_cost": 10.0, "old_price": 100.0}) == 50
    assert discount({"total_price": 60.0}) is None and discount({"total_price": 99.9, "old_price": 100.0}) is None
