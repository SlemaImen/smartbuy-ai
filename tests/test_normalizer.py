"""Unit tests for the product normalizer."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from models.product import Product
from tools.product_normalizer import ProductNormalizer


def _make_raw_product(**overrides) -> Product:
    defaults = {
        "source": "test",
        "offer_id": "R-001",
        "name": "Test Laptop",
        "price": 800.0,
        "currency": "EUR",
        "condition": "new",
        "specs": {
            "cpu": "Intel i5",
            "ram_gb": 16,
            "storage_gb": 512,
            "storage_type": "SSD",
            "battery_hours": 10.0,
        },
        "shipping_cost": 15.0,
        "warranty_months": 24,
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestProductNormalizer:
    normalizer = ProductNormalizer()

    def test_basic_normalization(self):
        raw = _make_raw_product()
        norm = self.normalizer.normalize(raw)
        assert norm.ram_gb == 16
        assert norm.storage_gb == 512
        assert norm.total_price == 815.0
        assert norm.missing_fields == []

    def test_missing_fields_tracked(self):
        raw = _make_raw_product(specs={"cpu": "Intel i5"}, shipping_cost=None, warranty_months=None)
        norm = self.normalizer.normalize(raw)
        assert "ram_gb" in norm.missing_fields
        assert "storage_gb" in norm.missing_fields
        assert "battery_hours" in norm.missing_fields
        assert "shipping_cost" in norm.missing_fields
        assert "warranty_months" in norm.missing_fields

    def test_total_price_without_shipping(self):
        raw = _make_raw_product(shipping_cost=None)
        norm = self.normalizer.normalize(raw)
        assert norm.total_price == 800.0

    def test_deduplication_keeps_cheaper(self):
        expensive = _make_raw_product(
            offer_id="E-001", brand="HP", model="ProBook", price=900, shipping_cost=20
        )
        cheap = _make_raw_product(
            offer_id="C-001", brand="HP", model="ProBook", price=850, shipping_cost=10
        )
        result = self.normalizer.normalize_all([expensive, cheap])
        assert len(result) == 1
        assert result[0].offer_id == "C-001"

    def test_different_models_not_deduped(self):
        a = _make_raw_product(offer_id="A", brand="HP", model="ProBook 450")
        b = _make_raw_product(offer_id="B", brand="HP", model="ProBook 460")
        result = self.normalizer.normalize_all([a, b])
        assert len(result) == 2
