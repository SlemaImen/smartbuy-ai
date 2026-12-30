"""Prepares a purchase, waits for the authorization, then sends it to the right merchant."""

import uuid
from datetime import datetime, timedelta
from typing import Any, Callable

from qavyn.domain.entities.order import Authorization, CartItem, Check, CheckoutSession, Order, PurchaseRequest, money, now
from qavyn.domain.policies.purchase_policy import SESSION_MINUTES, PurchaseRefused, review, verify_execution
from qavyn.infrastructure import demo
from qavyn.infrastructure.external.merchants.base_adapter import AdapterError, MerchantAdapter
from qavyn.infrastructure.external.merchants.redirect_adapter import RedirectAdapter
from qavyn.infrastructure.external.merchants.sandbox_adapter import SandboxAdapter
from qavyn.infrastructure.external.merchants.shopify_adapter import ShopifyAdapter
from qavyn.infrastructure.external.shopify.shopify_client import ShopifyClient
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.security.audit import AuditLogger
from qavyn.security.authorization import PurchaseAuthorization
from qavyn.security.spending_limits import SpendingLimits


def default_adapters() -> list[MerchantAdapter]:
    """In order of preference for a real purchase. None in the public demo: only the sandbox is left."""
    if demo.enabled():
        return []
    return [ShopifyAdapter(ShopifyClient.from_env()), RedirectAdapter()]


class CheckoutManager:
    def __init__(
        self, store: PurchaseStore, preferences: dict[str, Any] | None = None,
        adapters: list[MerchantAdapter] | None = None, clock: Callable[[], datetime] = now,
    ):
        self.store = store
        self.limits = SpendingLimits.from_preferences(preferences or {})
        self.adapters = default_adapters() if adapters is None else adapters
        self.sandbox = SandboxAdapter()
        self.clock = clock
        self.audit = AuditLogger(store)

    def adapter_for(self, items: list[CartItem], sandbox: bool) -> MerchantAdapter:
        if sandbox:
            return self.sandbox
        adapter = next((a for a in self.adapters if all(a.supports(i) for i in items)), None)
        if adapter is None:
            raise PurchaseRefused("unsupported")
        return adapter

    def _adapter(self, mode: str) -> MerchantAdapter:
        adapter = next((a for a in [self.sandbox, *self.adapters] if a.mode == mode), None)
        if adapter is None:
            raise PurchaseRefused("unsupported")
        return adapter

    def prepare(self, request: PurchaseRequest) -> CheckoutSession:
        """Check everything that can be checked. Nothing is bought. Raises PurchaseRefused."""
        if len({i.seller for i in request.items}) != 1:
            raise PurchaseRefused("several_merchants")
        adapter = self.adapter_for(request.items, request.sandbox)
        items, checks, links, shipping = [], [], {}, 0.0
        for item in request.items:
            try:
                found = adapter.verify(item, request.country)
            except AdapterError as exc:
                raise PurchaseRefused(exc.reason) from None
            name = {"name": item.name[:60]}
            if found.price is None:
                checks.append(Check(key="price_unknown", status="warning", values=name))
            elif money(found.price) != money(item.unit_price):
                checks.append(Check(key="price_changed", status="warning", values={
                    **name, "old": f"{item.unit_price:.2f}", "new": f"{found.price:.2f}",
                }))
            else:
                checks.append(Check(key="price_same", status="ok", values=name))
            stock = {"available": "ok", "unknown": "warning", "unavailable": "blocked"}[found.status]
            checks.append(Check(key=f"stock_{found.status}", status=stock, values=name))
            items.append(item.model_copy(update={
                "unit_price": item.unit_price if found.price is None else found.price, "shipping_cost": found.shipping,
            }))
            shipping = None if shipping is None or found.shipping is None else shipping + found.shipping
            if found.link:
                links[item.offer_id] = found.link
        checks.append(Check(key="shipping_unknown", status="warning") if shipping is None else Check(key="shipping_known", status="ok"))
        at = self.clock()
        checkout = CheckoutSession(
            id=uuid.uuid4().hex, mode=adapter.mode, merchant=request.items[0].seller or "?", items=items,
            shipping=shipping, country=request.country, postal_code=request.postal_code, outcome=request.outcome,
            links=links, created_at=at, expires_at=at + timedelta(minutes=SESSION_MINUTES),
        )
        checkout.checks = checks + review(checkout, self.store.orders(), self.limits, at)
        self.store.save_checkout(checkout)
        self.audit.record(
            "prepared", checkout.id, mode=checkout.mode, merchant=checkout.merchant, amount=checkout.total,
            currency=checkout.currency, items=len(items), country=checkout.country, blocked=checkout.blocked,
        )
        return checkout

    def authorize(self, checkout_id: str, seen: str) -> Authorization:
        """The person clicked on the authorization button. Raises PurchaseRefused."""
        checkout = self.store.checkout(checkout_id)
        try:
            if checkout is None:
                raise PurchaseRefused("unknown_checkout")
            authorization = PurchaseAuthorization(self.store).grant(checkout, seen, self.clock())
        except PurchaseRefused as exc:
            self.audit.record("refused", checkout_id, reason=exc.reason)
            raise
        self.audit.record("authorized", checkout_id, amount=authorization.amount, currency=checkout.currency)
        return authorization

    def execute(self, checkout_id: str, authorization_id: str) -> Order:
        """Send an authorized purchase, once. Asking again returns the same order. Raises PurchaseRefused."""
        if done := self.store.order_of(checkout_id):
            if done.status == "processing":
                # The app stopped at the worst moment: say so rather than buy twice.
                done = self.store.save_order(done.model_copy(update={"status": "unknown", "reason": "interrupted"}))
            return done
        checkout = self.store.checkout(checkout_id)
        authorization = self.store.authorization(authorization_id)
        try:
            verify_execution(checkout, authorization, self.store.orders(), self.limits, self.clock())
            if not self.store.use_authorization(authorization.id):
                raise PurchaseRefused("already_used")
        except PurchaseRefused as exc:
            self.audit.record("refused", checkout_id, reason=exc.reason)
            raise

        order = Order(
            id=uuid.uuid4().hex, checkout_id=checkout.id, mode=checkout.mode, merchant=checkout.merchant,
            items=checkout.items, shipping=checkout.shipping, amount=checkout.total, currency=checkout.currency,
            created_at=self.clock(), content=checkout.content,
        )
        # Written first, so that a second attempt finds it whatever happens next.
        if not self.store.create_order(order):
            return self.store.order_of(checkout_id)
        try:
            order = self._adapter(checkout.mode).execute(checkout, order)
        except AdapterError as exc:
            order = order.model_copy(update={"status": "failed", "reason": exc.reason})
        self.store.save_order(order)
        self.audit.record(
            "executed", checkout.id, order_id=order.id, mode=order.mode, status=order.status, reason=order.reason,
            amount=order.amount, currency=order.currency, reference=order.reference,
        )
        if order.status != "failed":
            for item in checkout.items:
                self.store.remove(item.offer_id)
        return order
