"""What every merchant integration must provide."""

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel

from qavyn.domain.entities.order import CartItem, CheckoutSession, Mode, Order


class AdapterError(Exception):
    """The merchant could not be reached or refused. `reason` is a key without its `reason_` prefix."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Verified(BaseModel):
    """Current state of one product at the merchant. `unknown` when the source does not tell."""

    status: Literal["available", "unavailable", "unknown"]
    price: float | None = None
    # For one item; None when it is only known on the merchant's page.
    shipping: float | None = None
    link: str | None = None


class MerchantAdapter(ABC):
    mode: Mode

    @abstractmethod
    def supports(self, item: CartItem) -> bool:
        """Whether this adapter can sell the product."""

    @abstractmethod
    def verify(self, item: CartItem, country: str) -> Verified:
        """Check price and availability now. Raises AdapterError."""

    @abstractmethod
    def execute(self, checkout: CheckoutSession, order: Order) -> Order:
        """Send an authorized purchase and return the updated order. Raises AdapterError.

        `confirmed` may only be set from a reliable answer of the merchant.
        """

    def refresh(self, order: Order) -> Order:
        """Ask the merchant for news. By default there is no way to know."""
        return order

    def can_refresh(self, order: Order) -> bool:
        return False
