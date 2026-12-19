"""SerpApi Google Shopping connector."""

import hashlib
import logging
import os
import re
from dataclasses import dataclass
from typing import Any

import requests
from dotenv import load_dotenv

from models.product import Product


SERPAPI_SEARCH_URL = "https://serpapi.com/search"
logger = logging.getLogger(__name__)

load_dotenv()


@dataclass
class GoogleShoppingSearch:
    products: list[Product]
    status: str
    message: str | None = None


def _parse_price(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None

    match = re.search(r"(\d[\d\s]*(?:[.,]\d+)?)", value)
    if not match:
        return None
    number = match.group(1).replace(" ", "").replace(",", ".")
    try:
        return float(number)
    except ValueError:
        return None


def _parse_shipping(result: dict[str, Any]) -> float | None:
    text = " ".join(
        str(result.get(field, "") or "")
        for field in ("delivery", "shipping")
    ).lower()
    if not text:
        return None
    if any(word in text for word in ("free", "gratuit", "gratis", "livraison gratuite")):
        return 0.0

    match = re.search(r"(?:[$€£]\s*|(\d+)\s*€?\s*\+?\s*)", text)
    if match:
        price = _parse_price(match.group(0))
        return price
    return None


def _extract_specs(title: str) -> dict[str, Any]:
    specs: dict[str, Any] = {}

    ram_match = re.search(
        r"(\d+)\s*(?:gb|go)\s*(?:ddr\d*\s*)?(?:ram|memory)",
        title,
        re.I,
    )
    if not ram_match:
        ram_match = re.search(r"(?:ram|memory)\s*(?:of\s*)?(\d+)\s*(?:gb|go)", title, re.I)
    if ram_match:
        specs["ram_gb"] = int(ram_match.group(1))

    storage_matches = re.findall(
        r"(\d+(?:\s*[.,]\s*\d+)?)\s*(tb|gb)\b",
        title,
        re.I,
    )
    if storage_matches:
        storage_candidates = []
        for size_text, unit in storage_matches:
            size = float(size_text.replace(" ", "").replace(",", "."))
            size_gb = int(size * 1024) if unit.lower() == "tb" else int(size)
            storage_candidates.append(size_gb)
        storage_gb = max(storage_candidates)
        specs["storage_gb"] = storage_gb
        specs["storage_type"] = "SSD" if re.search(r"\bssd\b", title, re.I) else None

    for cpu_pattern in (
        r"(?:intel\s+)?core\s+(?:i\d|ultra\s*\d)[\w\s-]*",
        r"amd\s+ryzen\s+\d[\w\s-]*",
    ):
        cpu_match = re.search(cpu_pattern, title, re.I)
        if cpu_match:
            specs["cpu"] = cpu_match.group(0).strip()
            break

    return specs


def _extract_brand(title: str) -> str | None:
    brands = ("HP", "Lenovo", "Dell", "Acer", "ASUS", "Apple", "MSI", "Samsung", "LG")
    for brand in brands:
        if re.search(rf"\b{re.escape(brand)}\b", title, re.I):
            return "ASUS" if brand.upper() == "ASUS" else brand
    return None


def google_shopping_result_to_product(
    result: dict[str, Any],
    country: str = "BE",
    currency: str = "EUR",
) -> Product | None:
    title = str(result.get("title") or "").strip()
    price = _parse_price(result.get("extracted_price"))
    if price is None:
        price = _parse_price(result.get("price"))
    if not title or price is None:
        return None

    offer_id = str(
        result.get("product_id")
        or result.get("serpapi_product_api", "")
        or result.get("link")
        or f"{title}|{price}"
    )
    if len(offer_id) > 120 or "://" in offer_id:
        offer_id = hashlib.sha1(offer_id.encode("utf-8")).hexdigest()[:20]

    specs = _extract_specs(title)
    brand = _extract_brand(title)

    condition = "used" if re.search(r"\bused\b|\boccasion\b", title, re.I) else None
    if re.search(r"\brefurbished\b|\breconditionné\b", title, re.I):
        condition = "refurbished"
    if condition is None:
        condition = "new"

    return Product(
        source="google_shopping",
        offer_id=f"GS-{offer_id}",
        name=title,
        brand=brand,
        model=title,
        price=price,
        currency=currency,
        condition=condition,
        url=result.get("link") or result.get("product_link"),
        image_url=result.get("thumbnail"),
        specs=specs,
        seller_name=result.get("source"),
        seller_rating=None,
        review_count=result.get("reviews"),
        review_score=result.get("rating"),
        shipping_cost=_parse_shipping(result),
        delivery_country=country,
    )


def search_google_shopping(
    query: str,
    category: str = "laptop",
    country: str = "BE",
    max_results: int = 20,
) -> GoogleShoppingSearch:
    api_key = os.getenv("SERPAPI_API_KEY") or os.getenv("SERP_API_KEY")
    if not api_key:
        logger.warning("SerpApi search skipped: no API key is configured.")
        return GoogleShoppingSearch(
            products=[],
            status="missing_key",
            message=(
                "SerpApi API key is not configured. Add SERPAPI_API_KEY to your .env file; "
                "no local demo products were used."
            ),
        )

    country_code = country.lower()
    language = "fr" if country_code in {"be", "fr"} else "nl" if country_code == "nl" else "de"
    logger.info(
        "SerpApi request: prompt=%r category=%s country=%s",
        query,
        category,
        country_code,
    )

    try:
        response = requests.get(
            SERPAPI_SEARCH_URL,
            params={
                "api_key": api_key,
                "engine": "google_shopping",
                "q": f"{query} {category}".strip(),
                "gl": country_code,
                "hl": language,
                "num": max_results,
            },
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        logger.error("SerpApi returned HTTP %s.", status_code or "unknown")
        if status_code == 401:
            message = "SerpApi rejected the API key (HTTP 401). Check SERPAPI_API_KEY in your .env file."
        elif status_code == 403:
            message = "SerpApi denied this request (HTTP 403). Check your account and API access."
        elif status_code == 429:
            message = "SerpApi request limit reached (HTTP 429). Check your account quota."
        else:
            message = (
                f"SerpApi returned HTTP {status_code}. "
                "Check your API key, account limits, and search settings."
                if status_code
                else "SerpApi returned an HTTP error. Check your API settings."
            )
        return GoogleShoppingSearch(
            products=[],
            status="error",
            message=message,
        )
    except requests.RequestException as exc:
        logger.error("SerpApi request failed: %s", type(exc).__name__)
        return GoogleShoppingSearch(
            products=[],
            status="error",
            message="Could not reach SerpApi. Check your connection and API settings.",
        )
    except ValueError:
        logger.error("SerpApi returned invalid JSON.")
        return GoogleShoppingSearch(
            products=[],
            status="error",
            message="SerpApi returned an invalid response.",
        )

    if not isinstance(payload, dict):
        logger.error("SerpApi returned an unexpected response type.")
        return GoogleShoppingSearch(
            products=[],
            status="error",
            message="SerpApi returned an unexpected response.",
        )
    if payload.get("error"):
        logger.error("SerpApi rejected the search request.")
        return GoogleShoppingSearch(
            products=[],
            status="error",
            message="SerpApi rejected the search. Check your API key and account limits.",
        )

    currency = "EUR"
    products = [
        product
        for item in payload.get("shopping_results", [])
        if isinstance(item, dict)
        if (product := google_shopping_result_to_product(item, country, currency)) is not None
    ]
    if not products:
        logger.info("SerpApi search completed with no usable product results.")
        return GoogleShoppingSearch(
            products=[],
            status="no_results",
            message="SerpApi returned no usable Google Shopping products for this search.",
        )
    products = products[:max_results]
    logger.info("SerpApi search returned %d usable products.", len(products))
    return GoogleShoppingSearch(products=products, status="live")
