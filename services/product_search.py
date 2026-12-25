"""Search live offers for a structured request and normalize them."""

import logging
from dataclasses import dataclass, field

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
    return SearchOutcome(search.status, search.message, ProductNormalizer().normalize_all(search.products))
