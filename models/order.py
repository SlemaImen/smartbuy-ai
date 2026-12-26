"""Cart, checkout, authorization and order. Amounts are computed here, never by a language model."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

Mode = Literal["sandbox", "shopify", "redirect"]
OrderStatus = Literal[
    "processing",        # sent to the merchant, no answer yet
    "confirmed",         # the merchant, or the sandbox, confirmed it
    "awaiting_payment",  # to be paid on the merchant's hosted page
    "redirected",        # sent to the seller's site: the app cannot know what happened there
    "declared",          # the person says they bought it
    "failed", "cancelled", "refunded",
    "unknown",           # interrupted while it was being sent
]
MAX_QUANTITY = 10


def now() -> datetime:
    return datetime.now(timezone.utc)


def money(value: float) -> int:
    """Whole cents, so that sums are exact."""
    return round(value * 100)


class CartItem(BaseModel):
    """A product as it was when added. The price is checked again before a purchase."""

    offer_id: str
    name: str
    seller: str | None = None
    brand: str | None = None
    source: str = ""
    url: str | None = None
    image_url: str | None = None
    detail_token: str | None = None
    unit_price: float = Field(ge=0)
    shipping_cost: float | None = None
    currency: str = "EUR"
    quantity: int = Field(1, ge=1, le=MAX_QUANTITY)
    collected_at: str = ""

    @classmethod
    def from_product(cls, product: dict[str, Any], quantity: int = 1) -> "CartItem":
        shipping = product.get("shipping_cost")
        return cls(
            offer_id=product["offer_id"], name=product["name"], seller=product.get("seller_name"),
            brand=product.get("brand"), source=product.get("source") or "", url=product.get("url"),
            image_url=product.get("image_url"), detail_token=product.get("detail_token"),
            unit_price=round(product["total_price"] - (shipping or 0), 2), shipping_cost=shipping,
            currency=product.get("currency") or "EUR", quantity=quantity,
            collected_at=str(product.get("collected_at") or ""),
        )

    @property
    def subtotal(self) -> float:
        return money(self.unit_price) * self.quantity / 100


class Check(BaseModel):
    """One verification. `key` is a translation key without its `check_` prefix."""

    key: str
    status: Literal["ok", "warning", "blocked"]
    values: dict[str, Any] = Field(default_factory=dict)


class PurchaseRequest(BaseModel):
    """What the person asks the checkout agent to prepare."""

    items: list[CartItem] = Field(min_length=1)
    sandbox: bool = True
    country: str = "BE"
    postal_code: str = ""
    # Sandbox only: what the simulated payment must answer.
    outcome: Literal["approved", "declined", "error"] = "approved"


class CheckoutSession(BaseModel):
    """A purchase ready to be authorized."""

    id: str
    mode: Mode
    merchant: str
    items: list[CartItem]
    shipping: float | None = None
    country: str = "BE"
    postal_code: str = ""
    outcome: Literal["approved", "declined", "error"] = "approved"
    checks: list[Check] = Field(default_factory=list)
    # Direct page of the seller for each product, when known.
    links: dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=now)
    expires_at: datetime

    @property
    def subtotal(self) -> float:
        return sum(money(i.unit_price) * i.quantity for i in self.items) / 100

    @property
    def total(self) -> float:
        """Products plus the shipping, when it is known."""
        return (money(self.subtotal) + money(self.shipping or 0)) / 100

    @property
    def currency(self) -> str:
        return self.items[0].currency

    @property
    def blocked(self) -> bool:
        return any(c.status == "blocked" for c in self.checks)

    @property
    def content(self) -> str:
        """Identifies what is bought, whatever the attempt."""
        return self._digest([self.mode, self.merchant, sorted([i.offer_id, i.quantity] for i in self.items)])

    @property
    def fingerprint(self) -> str:
        """Changes as soon as anything the person agreed to changes."""
        return self._digest([
            self.id, self.content, sorted([i.offer_id, money(i.unit_price)] for i in self.items),
            None if self.shipping is None else money(self.shipping), self.currency, self.country, self.postal_code,
        ])

    @staticmethod
    def _digest(data: Any) -> str:
        return hashlib.sha256(json.dumps(data).encode()).hexdigest()


class Authorization(BaseModel):
    """The person's agreement to one exact purchase. Works once."""

    id: str
    checkout_id: str
    fingerprint: str
    amount: float
    expires_at: datetime


class OrderLink(BaseModel):
    name: str
    url: str


class Order(BaseModel):
    id: str
    checkout_id: str
    mode: Mode
    merchant: str
    status: OrderStatus = "processing"
    # Translation key without its `reason_` prefix.
    reason: str | None = None
    items: list[CartItem]
    shipping: float | None = None
    amount: float
    # What the merchant says was paid; it can differ once shipping and taxes are added.
    paid_amount: float | None = None
    currency: str = "EUR"
    reference: str | None = None
    external_id: str | None = None
    # A test order of a real platform: no money moved.
    test: bool = False
    links: list[OrderLink] = Field(default_factory=list)
    fulfillment: str | None = None
    tracking: list[OrderLink] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)
    content: str = ""

    @property
    def simulated(self) -> bool:
        return self.mode == "sandbox" or self.test

    @property
    def spent(self) -> float:
        return self.amount if self.paid_amount is None else self.paid_amount
