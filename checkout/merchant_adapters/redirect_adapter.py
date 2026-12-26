"""Sellers without a purchase API: the person finishes on the seller's own site."""

from typing import Any, Callable

from checkout.merchant_adapters.base_adapter import AdapterError, MerchantAdapter, Verified
from checkout.payment_service import hosted_url
from models.order import CartItem, CheckoutSession, Order, OrderLink
from services.trust_analysis import find_store, is_in_stock, seller_facts
from tools import serpapi_google_shopping as google


class RedirectAdapter(MerchantAdapter):
    mode = "redirect"

    def __init__(self, fetch: Callable[[str], dict[str, Any]] | None = None):
        self.fetch = fetch or (lambda token: google.fetch_product_page(token))

    def supports(self, item: CartItem) -> bool:
        return hosted_url(item.url) is not None

    def verify(self, item: CartItem, country: str) -> Verified:
        """Reads the product page again: one search request."""
        if not item.detail_token:
            return Verified(status="unknown", link=hosted_url(item.url))
        try:
            page = self.fetch(item.detail_token)
        except google.SerpApiError:
            return Verified(status="unknown", link=hosted_url(item.url))
        offer = {"seller_name": item.seller}
        store = find_store(offer, page)
        if store is None:
            return Verified(status="unknown", link=hosted_url(item.url))
        stock = seller_facts(offer, page).get("availability")
        status = "unknown" if stock is None else "available" if is_in_stock(offer, page) else "unavailable"
        return Verified(
            status=status, price=store["price"], shipping=store["shipping"],
            link=hosted_url(store["url"]) or hosted_url(item.url),
        )

    def execute(self, checkout: CheckoutSession, order: Order) -> Order:
        links = [(i.name, hosted_url(checkout.links.get(i.offer_id) or i.url)) for i in checkout.items]
        if not all(url for _, url in links):
            raise AdapterError("no_link")
        return order.model_copy(update={
            "status": "redirected", "links": [OrderLink(name=name, url=url) for name, url in links],
        })
