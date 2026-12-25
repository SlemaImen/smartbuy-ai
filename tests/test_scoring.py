"""Unit tests for the Utility-Based Agent scoring."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from models.customer_request import CustomerRequest, HardConstraints, Preferences
from models.product import NormalizedProduct, FilterResult
from services.utility_agent import UtilityAgent


def _make_product(**overrides) -> NormalizedProduct:
    defaults = {
        "source": "test",
        "offer_id": "T-001",
        "name": "Test Laptop",
        "price": 800.0,
        "currency": "EUR",
        "ram_gb": 16,
        "storage_gb": 512,
        "total_price": 800.0,
        "review_score": 4.0,
        "review_count": 100,
        "battery_hours": 10.0,
        "warranty_months": 24,
    }
    defaults.update(overrides)
    return NormalizedProduct(**defaults)


def _wrap_accepted(products: list[NormalizedProduct]) -> list[FilterResult]:
    return [FilterResult(product=p, eligible=True) for p in products]


def _make_request(**pref_overrides) -> CustomerRequest:
    prefs = {
        "priority_price": 0.3,
        "priority_performance": 0.3,
        "priority_reviews": 0.2,
        "priority_battery": 0.1,
        "priority_warranty": 0.1,
    }
    prefs.update(pref_overrides)
    return CustomerRequest(
        raw_query="test",
        preferences=Preferences(**prefs),
    )


class TestUtilityAgent:
    agent = UtilityAgent()

    def test_single_product_gets_rank_1(self):
        products = [_make_product()]
        ranked = self.agent.rank(_wrap_accepted(products), _make_request())
        assert len(ranked) == 1
        assert ranked[0].rank == 1

    def test_cheaper_product_scores_higher_on_price(self):
        cheap = _make_product(offer_id="CHEAP", total_price=500.0, price=500.0)
        expensive = _make_product(offer_id="EXP", total_price=1000.0, price=1000.0)
        ranked = self.agent.rank(
            _wrap_accepted([cheap, expensive]),
            _make_request(priority_price=1.0, priority_performance=0, priority_reviews=0, priority_battery=0, priority_warranty=0),
        )
        assert ranked[0].product.offer_id == "CHEAP"

    def test_better_perf_scores_higher(self):
        strong = _make_product(offer_id="STRONG", ram_gb=32, storage_gb=1024)
        weak = _make_product(offer_id="WEAK", ram_gb=8, storage_gb=256)
        ranked = self.agent.rank(
            _wrap_accepted([strong, weak]),
            _make_request(priority_price=0, priority_performance=1.0, priority_reviews=0, priority_battery=0, priority_warranty=0),
        )
        assert ranked[0].product.offer_id == "STRONG"

    def test_identical_products_same_score(self):
        a = _make_product(offer_id="A")
        b = _make_product(offer_id="B")
        ranked = self.agent.rank(_wrap_accepted([a, b]), _make_request())
        assert ranked[0].total_score == ranked[1].total_score

    def test_empty_list(self):
        ranked = self.agent.rank([], _make_request())
        assert ranked == []

    def test_weight_sensitivity(self):
        cheap = _make_product(offer_id="CHEAP", total_price=400, price=400, ram_gb=8, storage_gb=256)
        powerful = _make_product(offer_id="POWER", total_price=900, price=900, ram_gb=32, storage_gb=1024)

        price_first = self.agent.rank(
            _wrap_accepted([cheap, powerful]),
            _make_request(priority_price=0.9, priority_performance=0.1, priority_reviews=0, priority_battery=0, priority_warranty=0),
        )
        perf_first = self.agent.rank(
            _wrap_accepted([cheap, powerful]),
            _make_request(priority_price=0.1, priority_performance=0.9, priority_reviews=0, priority_battery=0, priority_warranty=0),
        )
        assert price_first[0].product.offer_id == "CHEAP"
        assert perf_first[0].product.offer_id == "POWER"

    def test_missing_review_gets_zero(self):
        no_reviews = _make_product(offer_id="NR", review_score=None, review_count=None)
        ranked = self.agent.rank(_wrap_accepted([no_reviews]), _make_request())
        assert ranked[0].breakdown.reviews_score == 0.0
