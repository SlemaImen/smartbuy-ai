"""Unit tests for the Goal-Based Agent penalty scoring."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from models.customer_request import CustomerRequest, HardConstraints, Preferences
from models.product import NormalizedProduct
from services.goal_based_agent import GoalBasedAgent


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
    }
    constraints.update(constraint_overrides)
    return CustomerRequest(
        raw_query="test",
        hard_constraints=HardConstraints(**constraints),
    )


class TestGoalBasedAgent:
    agent = GoalBasedAgent()

    def test_all_goals_met(self):
        score = self.agent.evaluate(_make_product(), _make_request())
        assert score.meets_budget is True
        assert score.meets_ram is True
        assert score.meets_storage is True
        assert score.total_penalty == 0.0
        assert score.goal_score == 100.0

    def test_budget_exceeded_produces_penalty(self):
        product = _make_product(total_price=1200.0)
        score = self.agent.evaluate(product, _make_request())
        assert score.meets_budget is False
        assert score.budget_penalty > 0
        assert score.goal_score < 100.0

    def test_budget_penalty_proportional(self):
        small_over = _make_product(offer_id="SMALL", total_price=1050.0)
        big_over = _make_product(offer_id="BIG", total_price=1500.0)
        req = _make_request()
        s1 = self.agent.evaluate(small_over, req)
        s2 = self.agent.evaluate(big_over, req)
        assert s1.budget_penalty < s2.budget_penalty
        assert s1.goal_score > s2.goal_score

    def test_ram_shortfall(self):
        product = _make_product(ram_gb=8)
        score = self.agent.evaluate(product, _make_request())
        assert score.meets_ram is False
        assert score.ram_penalty > 0

    def test_storage_shortfall(self):
        product = _make_product(storage_gb=256)
        score = self.agent.evaluate(product, _make_request())
        assert score.meets_storage is False
        assert score.storage_penalty > 0

    def test_multiple_violations_accumulate(self):
        product = _make_product(total_price=1200.0, ram_gb=8, storage_gb=256)
        score = self.agent.evaluate(product, _make_request())
        assert score.total_penalty == round(
            score.budget_penalty + score.ram_penalty + score.storage_penalty, 2
        )

    def test_no_constraints_means_perfect_score(self):
        product = _make_product()
        req = CustomerRequest(raw_query="test", hard_constraints=HardConstraints())
        score = self.agent.evaluate(product, req)
        assert score.goal_score == 100.0

    def test_custom_penalty_factor(self):
        product = _make_product(total_price=1200.0)
        req = _make_request()
        mild = self.agent.evaluate(product, req, penalty_factor=0.2)
        harsh = self.agent.evaluate(product, req, penalty_factor=1.0)
        assert mild.budget_penalty < harsh.budget_penalty

    def test_evaluate_all(self):
        products = [
            _make_product(offer_id="A"),
            _make_product(offer_id="B", total_price=1200.0),
        ]
        scores = self.agent.evaluate_all(products, _make_request())
        assert len(scores) == 2
        assert scores[0].goal_score == 100.0
        assert scores[1].goal_score < 100.0
