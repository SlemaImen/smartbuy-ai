"""Product Research Agent: fetches specs, reviews and other sellers for one product."""

from typing import Any

from qavyn.infrastructure.external.serpapi.google_shopping import SerpApiError, fetch_product_page


class ProductResearchAgent:
    """Looks products up on demand; each product costs at most one SerpApi request."""

    def __init__(self, cache: dict[str, dict[str, Any]] | None = None):
        self.cache = cache if cache is not None else {}

    def research(self, product: dict[str, Any]) -> dict[str, Any]:
        """Return the product page. Raises SerpApiError when it cannot be fetched."""
        offer_id = product["offer_id"]
        if offer_id not in self.cache:
            token = product.get("detail_token")
            if not token:
                raise SerpApiError("No detail page is available for this product.")
            self.cache[offer_id] = fetch_product_page(token)
        return self.cache[offer_id]
