"""Search only the offers on promotion. One call costs one SerpApi request."""

from dataclasses import dataclass, field
from typing import Any

from qavyn.domain.services.product_normalizer import ProductNormalizer
from qavyn.domain.services.promotion_service import discount
from qavyn.infrastructure.external.serpapi.google_shopping import search_google_shopping


@dataclass
class PromotionSearch:
    status: str
    checked: int = 0
    products: list[dict[str, Any]] = field(default_factory=list)


def find_promotions(query: str, country: str) -> PromotionSearch:
    search = search_google_shopping(query, country=country, on_sale=True)
    # Duplicates go first: a promotion dearer than the same product elsewhere is not worth showing.
    offers = [p.model_dump(mode="json") for p in ProductNormalizer().normalize_all(search.products)]
    # Google's filter also lets offers without any reduction through.
    found = sorted((p for p in offers if discount(p)), key=lambda p: -discount(p))
    return PromotionSearch(search.status, len(offers), found)
