"""SerpApi Google Shopping connector."""

import hashlib
import html
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import requests
from dotenv import load_dotenv

from qavyn.config.brands import find_brands
from qavyn.config.settings import MAX_RESULTS_PER_PLATFORM, SERPAPI_ENGINE
from qavyn.domain.entities.product import Product
from qavyn.infrastructure import demo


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


_SIZE = r"(\d+(?:[.,]\d+)?)(\s*)(tb|to|gb|go)\b"


def _find_sizes(text: str) -> list[int]:
    """Return sizes in GB. A spaced lowercase "to" is the English word, not teraoctets."""
    sizes = []
    for number, space, unit in re.findall(_SIZE, text, re.I):
        if unit == "to" and space:
            continue
        value = float(number.replace(",", "."))
        sizes.append(int(value * 1024) if unit.lower() in ("tb", "to") else int(value))
    return sizes


def _extract_specs(title: str) -> dict[str, Any]:
    specs: dict[str, Any] = {}
    remaining = title

    ram_match = re.search(
        r"(\d+)\s*(?:gb|go)\s*(?:de\s+)?(?:(?:lp)?ddr\w*\s*)?(?:ram|memory|mémoire)", title, re.I
    ) or re.search(r"(?:ram|memory|mémoire)\s*(?:of\s*|de\s*|:\s*)?(\d+)\s*(?:gb|go)", title, re.I)
    if ram_match:
        specs["ram_gb"] = int(ram_match.group(1))
        remaining = title[:ram_match.start()] + " " + title[ram_match.end():]

    sizes = _find_sizes(remaining)
    if not ram_match and len(sizes) >= 2 and min(sizes) <= 64 and max(sizes) >= 4 * min(sizes):
        specs["ram_gb"] = min(sizes)
    if sizes and max(sizes) >= 16:
        specs["storage_gb"] = max(sizes)
        specs["storage_type"] = "SSD" if re.search(r"\bssd\b", title, re.I) else None

    for cpu_pattern in (
        r"(?:intel\s+)?core\s+(?:i\d|ultra\s*\d)[\w-]*",
        r"(?:amd\s+)?ryzen\s+\d[\w-]*",
        r"\bM[1-5](?:\s+(?:Pro|Max))?\b",
    ):
        cpu_match = re.search(cpu_pattern, title, re.I)
        if cpu_match:
            specs["cpu"] = cpu_match.group(0).strip()
            break

    return specs


def _extract_condition(title: str, second_hand: str | None) -> str:
    text = f"{title} {second_hand or ''}"
    if re.search(r"refurbished|reconditionn|renewed|generalüberholt|gereviseerd", text, re.I):
        return "refurbished"
    if second_hand or re.search(r"\bused\b|\boccasion\b|\bgebraucht|\btweedehands\b", text, re.I):
        return "used"
    return "new"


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

    old_price = _parse_price(result.get("extracted_old_price"))

    offer_id = str(
        result.get("product_id")
        or result.get("serpapi_product_api", "")
        or result.get("link")
        or f"{title}|{price}"
    )
    if len(offer_id) > 120 or "://" in offer_id:
        offer_id = hashlib.sha1(offer_id.encode("utf-8")).hexdigest()[:20]

    specs = _extract_specs(title)
    brands = find_brands(title)

    return Product(
        source="google_shopping",
        offer_id=f"GS-{offer_id}",
        name=title,
        brand=brands[0] if brands else None,
        model=title,
        price=price,
        currency=currency,
        old_price=old_price if old_price and old_price > price else None,
        condition=_extract_condition(title, result.get("second_hand_condition")),
        url=result.get("link") or result.get("product_link"),
        image_url=result.get("thumbnail"),
        specs=specs,
        seller_name=result.get("source"),
        seller_rating=None,
        review_count=result.get("reviews"),
        review_score=result.get("rating"),
        shipping_cost=_parse_shipping(result),
        delivery_country=country,
        detail_token=result.get("immersive_product_page_token"),
    )


class SerpApiError(Exception):
    """A search failed; the message is safe to show to the user."""

    def __init__(self, message: str, status: str = "error"):
        super().__init__(message)
        self.status = status


def _serpapi_get(params: dict[str, Any]) -> dict[str, Any]:
    api_key = os.getenv("SERPAPI_API_KEY") or os.getenv("SERP_API_KEY")
    if not api_key:
        logger.warning("SerpApi search skipped: no API key is configured.")
        raise SerpApiError(
            "SerpApi API key is not configured. Add SERPAPI_API_KEY to your .env file; "
            "no local demo products were used.",
            status="missing_key",
        )
    if demo.enabled() and not demo.take_request():
        raise SerpApiError("The demo has no search left for now.", status="demo_limit")

    try:
        response = requests.get(
            SERPAPI_SEARCH_URL, params={"api_key": api_key, **params}, timeout=30
        )
        response.raise_for_status()
        payload = response.json()
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        logger.error("SerpApi returned HTTP %s.", status_code or "unknown")
        messages = {
            401: "SerpApi rejected the API key (HTTP 401). Check SERPAPI_API_KEY in your .env file.",
            403: "SerpApi denied this request (HTTP 403). Check your account and API access.",
            429: "SerpApi request limit reached (HTTP 429). Check your account quota.",
        }
        raise SerpApiError(messages.get(
            status_code,
            f"SerpApi returned HTTP {status_code or 'error'}. "
            "Check your API key, account limits, and search settings.",
        )) from None
    except requests.RequestException as exc:
        logger.error("SerpApi request failed: %s", type(exc).__name__)
        raise SerpApiError(
            "Could not reach SerpApi. Check your connection and API settings."
        ) from None
    except ValueError:
        logger.error("SerpApi returned invalid JSON.")
        raise SerpApiError("SerpApi returned an invalid response.") from None

    if not isinstance(payload, dict):
        raise SerpApiError("SerpApi returned an unexpected response.")
    if payload.get("error"):
        if "hasn't returned any results" in str(payload["error"]):
            return {}
        logger.error("SerpApi rejected the search request.")
        raise SerpApiError("SerpApi rejected the search. Check your API key and account limits.")
    return payload


def search_google_shopping(
    query: str, country: str = "BE", max_results: int = MAX_RESULTS_PER_PLATFORM, on_sale: bool = False,
) -> GoogleShoppingSearch:
    country_code = country.lower()
    language = "fr" if country_code in {"be", "fr"} else "nl" if country_code == "nl" else "de"
    logger.info("SerpApi request: query=%r country=%s", query, country_code)
    key = f"{country_code}|{' '.join(query.lower().split())}" + ("|on_sale" if on_sale else "")
    cached = demo.cached_search(key) if demo.enabled() else None
    try:
        payload = cached[1] if cached else _serpapi_get({
            "engine": SERPAPI_ENGINE, "q": query, "gl": country_code, "hl": language,
            **({"on_sale": "true"} if on_sale else {}),
        })
    except SerpApiError as exc:
        return GoogleShoppingSearch(products=[], status=exc.status, message=str(exc))

    if demo.enabled() and not cached:
        demo.keep_search(key, payload)
    products = [
        product
        for item in payload.get("shopping_results", [])
        if isinstance(item, dict)
        if (product := google_shopping_result_to_product(item, country)) is not None
    ][:max_results]
    if not products:
        return GoogleShoppingSearch(
            products=[],
            status="no_results",
            message="SerpApi returned no usable Google Shopping products for this search.",
        )
    if cached:
        # These prices were seen when the search was made, not now.
        for product in products:
            product.collected_at = datetime.fromtimestamp(cached[0], timezone.utc)
    logger.info("SerpApi search returned %d usable products.", len(products))
    return GoogleShoppingSearch(products=products, status="live")


def _store_shipping(store: dict[str, Any]) -> float | None:
    if store.get("shipping_extracted") is not None:
        return store["shipping_extracted"]
    # Free shipping comes as a word, without an amount.
    free = re.search(r"gratuit|gratis|free|kostenlos", str(store.get("shipping") or ""), re.I)
    return 0.0 if free else None


def fetch_product_page(token: str) -> dict[str, Any]:
    """Return images, specs, reviews and sellers for one product. Raises SerpApiError."""
    data = _serpapi_get({
        "engine": "google_immersive_product", "page_token": token,
    }).get("product_results") or {}
    about = data.get("about_the_product") or {}

    stores = [
        {
            "name": store.get("name"),
            "url": store.get("link"),
            "price": store.get("extracted_price"),
            "shipping": _store_shipping(store),
            "rating": store.get("rating"),
            "reviews": store.get("reviews"),
            "total": store.get("extracted_total") or store.get("extracted_price"),
            "offers": store.get("details_and_offers") or [],
            "discount": store.get("discount"),
            "coupon": store.get("coupon"),
        }
        for store in data.get("stores", [])
        if store.get("extracted_price") is not None
    ]
    return {
        "title": data.get("title"),
        "images": data.get("thumbnails", [])[:5],
        "description": html.unescape(about.get("description") or ""),
        "features": [
            {"title": html.unescape(str(f.get("title", ""))), "value": html.unescape(str(f.get("value", "")))}
            for f in about.get("features", [])
        ],
        "rating": data.get("rating"),
        "review_count": data.get("reviews"),
        "rating_counts": {r["stars"]: r["amount"] for r in data.get("ratings") or [] if "stars" in r and "amount" in r},
        "reviews": [
            {key: review.get(key) for key in ("title", "text", "rating", "source", "date")}
            for review in data.get("user_reviews", [])[:5]
        ],
        "stores": sorted(stores, key=lambda s: s["total"]),
    }
