"""Rehearsal of a purchase. Nothing leaves the computer."""

from qavyn.domain.entities.order import CartItem, CheckoutSession, Order
from qavyn.infrastructure.external.merchants.base_adapter import MerchantAdapter, Verified
from qavyn.infrastructure.external.merchants.payment_service import SandboxPayment


class SandboxAdapter(MerchantAdapter):
    mode = "sandbox"

    def __init__(self, payment: SandboxPayment | None = None):
        self.payment = payment or SandboxPayment()

    def supports(self, item: CartItem) -> bool:
        return True

    def verify(self, item: CartItem, country: str) -> Verified:
        # The merchant is not asked: price and stock are said to be unverified. The cart's amounts are used.
        return Verified(status="unknown", shipping=item.shipping_cost)

    def execute(self, checkout: CheckoutSession, order: Order) -> Order:
        result = self.payment.charge(checkout.total, checkout.outcome, order.id)
        if result.status == "approved":
            return order.model_copy(update={"status": "confirmed", "reference": result.reference})
        return order.model_copy(update={"status": "failed", "reason": f"payment_{result.status}"})
