"""Search live offers for a structured request and normalize them."""

import logging
from dataclasses import dataclass, field

from config.stores import sold_by
from models.customer_request import CustomerRequest
from models.product import NormalizedProduct
from tools.product_normalizer import ProductNormalizer
from tools.serpapi_google_shopping import search_google_shopping

logger = logging.getLogger(__name__)
DEFAULT_COUNTRY = "BE"


@dataclass
class SearchOutcome:
    status: str
    notice: str | None = None
    products: list[NormalizedProduct] = field(default_factory=list)


def find_products(request: CustomerRequest) -> SearchOutcome:
    country = request.hard_constraints.delivery_country or DEFAULT_COUNTRY
    search = search_google_shopping(request.search_terms or request.raw_query, country=country)
    logger.info(
        "Internet search completed: status=%s products=%d country=%s",
        search.status, len(search.products), country,
    )
    normalizer = ProductNormalizer()
    products = [normalizer.normalize(product) for product in search.products]
    return SearchOutcome(search.status, search.message, unique_offers(products, request.stores))


def unique_offers(products: list[NormalizedProduct], stores: list[str]) -> list[NormalizedProduct]:
    """Remove duplicates, without letting another seller replace an offer of a requested shop."""
    deduplicate = ProductNormalizer().deduplicate
    if not stores:
        return deduplicate(products)
    wanted = [p for p in products if sold_by(p.seller_name, stores)]
    others = [p for p in products if not sold_by(p.seller_name, stores)]
    return deduplicate(wanted) + deduplicate(others)
