"""Unit tests for the Rule-Based Agent."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from models.customer_request import CustomerRequest, HardConstraints, Preferences
from models.product import NormalizedProduct
from services.rule_based_agent import RuleBasedAgent


def _make_product(**overrides) -> NormalizedProduct:
    defaults = {
        "source": "test",
        "offer_id": "T-001",
        "name": "Test Laptop",
        "price": 800.0,
        "currency": "EUR",
        "condition": "new",
        "ram_gb": 16,
        "storage_gb": 512,
        "storage_type": "SSD",
        "total_price": 815.0,
        "shipping_cost": 15.0,
        "delivery_country": "BE",
        "warranty_months": 24,
    }
    defaults.update(overrides)
    return NormalizedProduct(**defaults)


def _make_request(**constraint_overrides) -> CustomerRequest:
    constraints = {
        "max_budget": 1000,
        "min_ram_gb": 16,
        "min_storage_gb": 512,
        "storage_type": "SSD",
        "condition": "new",
        "delivery_country": "BE",
    }
    constraints.update(constraint_overrides)
    return CustomerRequest(
        raw_query="test",
        hard_constraints=HardConstraints(**constraints),
    )


class TestRuleBasedAgent:
    agent = RuleBasedAgent()

    def test_eligible_product(self):
        result = self.agent.filter(_make_product(), _make_request())
        assert result.eligible is True
        assert result.rejection_reasons == []

    def test_budget_exceeded(self):
        product = _make_product(total_price=1200.0)
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert any("Budget" in r for r in result.rejection_reasons)

    def test_ram_insufficient(self):
        product = _make_product(ram_gb=8)
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert any("RAM" in r for r in result.rejection_reasons)

    def test_storage_insufficient(self):
        product = _make_product(storage_gb=256)
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert any("Storage insufficient" in r for r in result.rejection_reasons)

    def test_condition_mismatch(self):
        product = _make_product(condition="refurbished")
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert any("Condition" in r for r in result.rejection_reasons)

    def test_delivery_country_mismatch(self):
        product = _make_product(delivery_country="US")
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert any("Delivery" in r for r in result.rejection_reasons)

    def test_multiple_failures(self):
        product = _make_product(ram_gb=4, total_price=1500.0)
        result = self.agent.filter(product, _make_request())
        assert result.eligible is False
        assert len(result.rejection_reasons) >= 2

    def test_filter_all_partitions(self):
        good = _make_product(offer_id="G-001")
        bad = _make_product(offer_id="B-001", ram_gb=4)
        accepted, rejected = self.agent.filter_all([good, bad], _make_request())
        assert len(accepted) == 1
        assert len(rejected) == 1
        assert accepted[0].product.offer_id == "G-001"
        assert rejected[0].product.offer_id == "B-001"
