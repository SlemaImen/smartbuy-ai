"""Shopify APIs. Storefront: products and carts, paid on Shopify's hosted checkout. Admin: order status.

Set in .env: SHOPIFY_STORE_DOMAIN, and optionally SHOPIFY_STOREFRONT_TOKEN and SHOPIFY_ADMIN_TOKEN
(scope read_orders). Tokens stay in request headers and are never logged.
"""

import logging
import os
import re
from typing import Any

import requests

from qavyn.domain.entities.product import Product
from qavyn.infrastructure import demo

logger = logging.getLogger(__name__)

API_VERSION = "2026-10"
TIMEOUT = 15
SOURCE = "Shopify"
PREFIX = "SH-"
_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")

_SEARCH = """query ($text: String!, $country: CountryCode!) @inContext(country: $country) {
  products(first: 20, query: $text) { nodes {
    title vendor handle onlineStoreUrl featuredImage { url }
    variants(first: 5) { nodes { id title availableForSale price { amount currencyCode } } }
  } } }"""
_PRODUCT = """query ($handle: String!, $country: CountryCode!) @inContext(country: $country) {
  product(handle: $handle) { variants(first: 100) { nodes {
    id availableForSale price { amount currencyCode } } } } }"""
_CART = """mutation ($input: CartInput!) { cartCreate(input: $input) {
  cart { id checkoutUrl totalQuantity cost { subtotalAmount { amount currencyCode } } }
  userErrors { field message } warnings { code message } } }"""
_ORDER = """query ($query: String!) { orders(first: 1, query: $query) { nodes {
  name test cancelledAt cartToken displayFinancialStatus displayFulfillmentStatus
  totalPriceSet { presentmentMoney { amount currencyCode } }
  fulfillments { trackingInfo { company number url } } } } }"""


class ShopifyError(Exception):
    """The store did not give a usable answer. The message never contains a token."""


class ShopifyClient:
    def __init__(
        self, domain: str, storefront_token: str | None = None, admin_token: str | None = None,
        endpoint: str | None = None,
    ):
        domain = domain.strip().lower().removeprefix("https://").rstrip("/")
        if not _DOMAIN.fullmatch(domain):
            raise ValueError("SHOPIFY_STORE_DOMAIN must be a domain name such as my-shop.myshopify.com")
        self.domain = domain
        self.storefront_token = storefront_token
        self.admin_token = admin_token
        self.endpoint = endpoint or f"https://{domain}/api/{API_VERSION}/graphql.json"

    @classmethod
    def from_env(cls) -> "ShopifyClient | None":
        domain = os.getenv("SHOPIFY_STORE_DOMAIN", "").strip()
        if not domain or demo.enabled():
            return None
        try:
            return cls(domain, os.getenv("SHOPIFY_STOREFRONT_TOKEN") or None, os.getenv("SHOPIFY_ADMIN_TOKEN") or None)
        except ValueError as exc:
            logger.error("Shopify is ignored: %s", exc)
            return None

    @property
    def source(self) -> str:
        return f"{SOURCE} ({self.domain})"

    def _post(self, url: str, headers: dict[str, str], query: str, variables: dict[str, Any]) -> dict[str, Any]:
        try:
            # No redirect: a token must not follow to another address.
            answer = requests.post(
                url, json={"query": query, "variables": variables}, headers=headers, timeout=TIMEOUT, allow_redirects=False,
            )
            body = answer.json() if answer.status_code == 200 else None
        except (requests.RequestException, ValueError) as exc:
            raise ShopifyError(f"Shopify could not be reached ({type(exc).__name__})") from None
        if not isinstance(body, dict) or body.get("errors") or not body.get("data"):
            raise ShopifyError(f"Shopify refused the request (HTTP {answer.status_code})")
        return body["data"]

    def _storefront(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        headers = {"X-Shopify-Storefront-Access-Token": self.storefront_token} if self.storefront_token else {}
        return self._post(self.endpoint, headers, query, variables)

    # ── Storefront ──────────────────────────────────────────────────────

    def search(self, text: str, country: str, currency: str = "EUR") -> list[Product]:
        """Products on sale, one per product: its first available variant."""
        found = []
        for node in self._storefront(_SEARCH, {"text": text, "country": country})["products"]["nodes"]:
            variant = next((
                v for v in node["variants"]["nodes"] if v["availableForSale"] and v["price"]["currencyCode"] == currency
            ), None)
            if variant is None:
                continue
            title = node["title"] + ("" if variant["title"] == "Default Title" else f" - {variant['title']}")
            found.append(Product(
                source=self.source, offer_id=PREFIX + variant["id"].rsplit("/", 1)[-1], name=title, model=title,
                brand=node.get("vendor") or None, price=float(variant["price"]["amount"]), currency=currency,
                url=node.get("onlineStoreUrl") or f"https://{self.domain}/products/{node['handle']}",
                image_url=(node.get("featuredImage") or {}).get("url"), seller_name=self.domain, delivery_country=country,
            ))
        return found

    def variant(self, offer_id: str, url: str, country: str) -> dict[str, Any] | None:
        """Current price and stock of a variant, read from its product. None if it is no longer sold."""
        handle = re.search(r"/products/([\w-]+)", url or "")
        if not handle:
            return None
        product = self._storefront(_PRODUCT, {"handle": handle.group(1), "country": country}).get("product")
        gid = f"gid://shopify/ProductVariant/{offer_id.removeprefix(PREFIX)}"
        return next((v for v in product["variants"]["nodes"] if v["id"] == gid), None) if product else None

    def create_cart(self, lines: dict[str, int], country: str, order_id: str) -> dict[str, Any]:
        """Create a cart and return it, with the address of the hosted checkout. Nothing is paid yet."""
        answer = self._storefront(_CART, {"input": {
            "lines": [
                {"merchandiseId": f"gid://shopify/ProductVariant/{offer_id.removeprefix(PREFIX)}", "quantity": quantity}
                for offer_id, quantity in lines.items()
            ],
            "buyerIdentity": {"countryCode": country},
            "attributes": [{"key": "qavyn_order", "value": order_id}],
        }})["cartCreate"]
        if answer["userErrors"] or not answer["cart"]:
            raise ShopifyError("Shopify refused the cart")
        return answer["cart"]

    # ── Admin ───────────────────────────────────────────────────────────

    def find_order(self, cart_token: str) -> dict[str, Any] | None:
        """The order made from a cart. Needs the store owner's token."""
        if not self.admin_token or not re.fullmatch(r"[\w-]+", cart_token):
            return None
        nodes = self._post(
            f"https://{self.domain}/admin/api/{API_VERSION}/graphql.json",
            {"X-Shopify-Access-Token": self.admin_token}, _ORDER, {"query": f"cart_token:{cart_token}"},
        )["orders"]["nodes"]
        # Checked again: an ignored filter would return somebody else's order.
        return next((n for n in nodes if n.get("cartToken") == cart_token), None)
