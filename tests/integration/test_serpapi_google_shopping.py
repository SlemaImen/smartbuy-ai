from qavyn.application.use_cases import search_products
from qavyn.application.workflows import shopping_workflow
from qavyn.infrastructure.external.serpapi import google_shopping
import pytest
import requests
from qavyn.infrastructure.external.serpapi.google_shopping import (
    GoogleShoppingSearch,
    google_shopping_result_to_product,
)


def test_google_shopping_result_conversion():
    result = {
        "product_id": "sample-product",
        "title": "HP ProBook 450 G10 16GB RAM 512GB SSD",
        "extracted_price": 879.0,
        "price": "€879.00",
        "link": "https://example.com/product",
        "thumbnail": "https://example.com/image.jpg",
        "source": "Example Store",
        "rating": 4.3,
        "reviews": 234,
        "delivery": "Free shipping",
    }

    product = google_shopping_result_to_product(result, country="BE")

    assert product is not None
    assert product.source == "google_shopping"
    assert product.brand == "HP"
    assert product.price == 879.0
    assert product.shipping_cost == 0.0
    assert product.delivery_country == "BE"
    assert product.specs["ram_gb"] == 16
    assert product.specs["storage_gb"] == 512


def test_pipeline_returns_no_local_products_when_api_key_is_missing(monkeypatch):
    monkeypatch.setattr(
        search_products,
        "search_google_shopping",
        lambda *args, **kwargs: GoogleShoppingSearch(
            products=[],
            status="missing_key",
            message=(
                "SerpApi API key is not configured. Add SERPAPI_API_KEY to your .env file; "
                "no local demo products were used."
            ),
        ),
    )

    result = shopping_workflow.run_pipeline("laptop neuf")

    assert result["data_source"] == "none"
    assert result["search_status"] == "missing_key"
    assert result["total_found"] == 0
    assert "no local demo products were used" in result["message"]


def test_empty_live_search_does_not_use_demo_fallback(monkeypatch):
    monkeypatch.setattr(
        search_products,
        "search_google_shopping",
        lambda *args, **kwargs: GoogleShoppingSearch(
            products=[],
            status="no_results",
            message="No live products found.",
        ),
    )
    result = shopping_workflow.run_pipeline("laptop neuf")

    assert result["data_source"] == "none"
    assert result["search_status"] == "no_results"
    assert result["search_notice"] == "No live products found."
    assert result["total_found"] == 0


def test_search_uses_serpapi_google_shopping_engine(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "shopping_results": [
                    {
                        "title": "HP ProBook 450 16GB RAM 512GB SSD",
                        "extracted_price": 879.0,
                        "product_id": "sample",
                    }
                ]
            }

    captured = {}

    def fake_get(url, *, params, timeout):
        captured.update(url=url, params=params, timeout=timeout)
        return FakeResponse()

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.delenv("SERP_API_KEY", raising=False)
    monkeypatch.setattr(google_shopping.requests, "get", fake_get)

    result = google_shopping.search_google_shopping(
        "laptop", country="BE"
    )

    assert result.status == "live"
    assert result.products[0].source == "google_shopping"
    assert captured["url"] == google_shopping.SERPAPI_SEARCH_URL
    assert captured["params"]["engine"] == "google_shopping"
    assert captured["params"]["api_key"] == "test-key"
    assert captured["params"]["gl"] == "be"


@pytest.mark.parametrize(
    ("status_code", "message_part"),
    [
        (401, "rejected the API key"),
        (403, "denied this request"),
        (429, "request limit reached"),
    ],
)
def test_http_errors_give_safe_actionable_messages(
    monkeypatch, status_code, message_part
):
    class FakeResponse:
        def __init__(self):
            self.status_code = status_code

        def raise_for_status(self):
            raise requests.HTTPError(
                "HTTP error", response=self
            )

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.delenv("SERP_API_KEY", raising=False)
    monkeypatch.setattr(
        google_shopping.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(),
    )

    result = google_shopping.search_google_shopping("laptop")

    assert result.status == "error"
    assert message_part in result.message
    assert "test-key" not in result.message
