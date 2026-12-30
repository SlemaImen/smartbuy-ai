"""Follows the orders: news from the merchant when it can be asked, else what the person says."""

from qavyn.application.use_cases.purchase_products import default_adapters
from qavyn.domain.entities.order import Order
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.external.merchants.base_adapter import AdapterError, MerchantAdapter
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.security.audit import AuditLogger

# The app cannot see these for itself.
UNVERIFIED = {"redirected", "awaiting_payment", "unknown"}


class OrderManager:
    def __init__(self, store: PurchaseStore, adapters: list[MerchantAdapter] | None = None):
        self.store = store
        self.adapters = default_adapters() if adapters is None else adapters
        self.audit = AuditLogger(store)

    def orders(self) -> list[Order]:
        return self.store.orders()

    def _adapter(self, order: Order) -> MerchantAdapter | None:
        return next((a for a in self.adapters if a.mode == order.mode and a.can_refresh(order)), None)

    def can_refresh(self, order: Order) -> bool:
        return self._adapter(order) is not None

    def refresh(self, order: Order) -> Order:
        """Ask the merchant. Raises PurchaseRefused when it does not answer."""
        adapter = self._adapter(order)
        if adapter is None:
            return order
        try:
            updated = adapter.refresh(order)
        except AdapterError as exc:
            raise PurchaseRefused(exc.reason) from None
        if updated.status != order.status or updated.fulfillment != order.fulfillment:
            self.audit.record(
                "updated", order.checkout_id, order_id=order.id, status=updated.status, reference=updated.reference,
                amount=updated.spent, test=updated.test,
            )
        return self.store.save_order(updated)

    def declare(self, order_id: str, bought: bool, reference: str = "") -> Order:
        """The person tells what happened on the seller's site. Never shown as a confirmation."""
        order = self.store.order(order_id)
        if order is None or order.simulated or order.status not in UNVERIFIED:
            raise PurchaseRefused("not_declarable")
        order.status = "declared" if bought else "cancelled"
        order.reason = None if bought else "not_bought"
        order.reference = reference.strip()[:60] or order.reference
        order.links = []
        self.audit.record("declared", order.checkout_id, order_id=order.id, status=order.status, reference=order.reference)
        return self.store.save_order(order)
