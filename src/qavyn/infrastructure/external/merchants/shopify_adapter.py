"""Purchase in the configured Shopify store. The person pays on Shopify's hosted checkout."""

import re

from qavyn.domain.entities.order import CartItem, CheckoutSession, Order, OrderLink, money
from qavyn.infrastructure.external.merchants.base_adapter import AdapterError, MerchantAdapter, Verified
from qavyn.infrastructure.external.merchants.payment_service import hosted_url
from qavyn.infrastructure.external.shopify.shopify_client import PREFIX, ShopifyClient, ShopifyError

_STATUS = {
    "PAID": "confirmed", "PARTIALLY_REFUNDED": "confirmed", "REFUNDED": "refunded",
    "VOIDED": "cancelled", "EXPIRED": "cancelled",
}


class ShopifyAdapter(MerchantAdapter):
    mode = "shopify"

    def __init__(self, client: ShopifyClient | None):
        self.client = client

    def supports(self, item: CartItem) -> bool:
        return self.client is not None and item.offer_id.startswith(PREFIX) and item.source == self.client.source

    def verify(self, item: CartItem, country: str) -> Verified:
        try:
            variant = self.client.variant(item.offer_id, item.url, country)
        except ShopifyError:
            raise AdapterError("merchant_unavailable") from None
        if not variant or not variant["availableForSale"] or variant["price"]["currencyCode"] != item.currency:
            return Verified(status="unavailable")
        return Verified(status="available", price=float(variant["price"]["amount"]), link=hosted_url(item.url))

    def execute(self, checkout: CheckoutSession, order: Order) -> Order:
        lines = {i.offer_id: i.quantity for i in checkout.items}
        try:
            cart = self.client.create_cart(lines, checkout.country, order.id)
        except ShopifyError:
            raise AdapterError("merchant_unavailable") from None
        cost = cart["cost"]["subtotalAmount"]
        # The amount agreed to is final: a new price needs a new agreement.
        if money(float(cost["amount"])) != money(checkout.subtotal) or cost["currencyCode"] != checkout.currency \
                or cart["totalQuantity"] != sum(lines.values()):
            raise AdapterError("changed")
        url, token = hosted_url(cart["checkoutUrl"]), re.match(r"gid://shopify/Cart/([\w-]+)", cart["id"])
        if not url or not token:
            raise AdapterError("no_link")
        return order.model_copy(update={
            "status": "awaiting_payment", "external_id": token.group(1),
            "links": [OrderLink(name=checkout.merchant, url=url)],
        })

    def can_refresh(self, order: Order) -> bool:
        return bool(self.client and self.client.admin_token and order.external_id and order.merchant == self.client.domain)

    def refresh(self, order: Order) -> Order:
        if not self.can_refresh(order):
            return order
        try:
            found = self.client.find_order(order.external_id)
        except ShopifyError:
            raise AdapterError("merchant_unavailable") from None
        if found is None:
            return order  # not paid yet
        status = "cancelled" if found.get("cancelledAt") else _STATUS.get(found["displayFinancialStatus"], "awaiting_payment")
        paid = found["totalPriceSet"]["presentmentMoney"]
        tracking = [
            OrderLink(name=" ".join(filter(None, (i.get("company"), i.get("number")))) or "-", url=hosted_url(i.get("url")) or "")
            for f in found.get("fulfillments") or [] for i in f.get("trackingInfo") or []
        ]
        return order.model_copy(update={
            "status": status, "reference": found["name"], "test": bool(found["test"]), "tracking": tracking,
            "fulfillment": found.get("displayFulfillmentStatus"),
            "paid_amount": float(paid["amount"]) if paid["currencyCode"] == order.currency else None,
            # Once paid, the payment page has no further use.
            "links": [] if status != "awaiting_payment" else order.links,
        })
