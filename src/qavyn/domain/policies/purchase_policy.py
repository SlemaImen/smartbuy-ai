"""What a purchase must respect, checked when it is prepared and again just before it is made."""

import re
from datetime import datetime, timedelta

from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.domain.entities.order import MAX_QUANTITY, Authorization, Check, CheckoutSession, Order
from qavyn.security.spending_limits import COUNTED, SpendingLimits, committed

SESSION_MINUTES = 15
AUTHORIZATION_MINUTES = 5
DUPLICATE_WINDOW = timedelta(minutes=30)
POSTAL_CODES = {"BE": r"[1-9]\d{3}", "FR": r"\d{5}", "DE": r"\d{5}", "NL": r"[1-9]\d{3} ?[A-Za-z]{2}"}


class PurchaseRefused(Exception):
    """The purchase breaks a rule. `reason` is a translation key without its `reason_` prefix."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def review(checkout: CheckoutSession, orders: list[Order], limits: SpendingLimits, at: datetime) -> list[Check]:
    """Rules that do not depend on the merchant."""
    postal = POSTAL_CODES.get(checkout.country, "")
    address_ok = checkout.country in SUPPORTED_COUNTRIES and bool(re.fullmatch(postal, checkout.postal_code.strip()))
    quantity_ok = all(1 <= i.quantity <= MAX_QUANTITY for i in checkout.items)
    currency_ok = len({i.currency for i in checkout.items}) == 1
    repeated = any(
        o.content == checkout.content and o.status in COUNTED and at - o.created_at < DUPLICATE_WINDOW for o in orders
    )
    checks = [
        Check(key="address", status="ok" if address_ok else "blocked", values={"country": checkout.country}),
        Check(key="quantity", status="ok" if quantity_ok and currency_ok else "blocked", values={"max": MAX_QUANTITY}),
    ]
    if repeated:
        checks.append(Check(key="duplicate", status="blocked"))
    return checks + limits.checks(checkout.total, committed(orders, checkout.mode == "sandbox", at))


def verify_execution(
    checkout: CheckoutSession | None, authorization: Authorization | None,
    orders: list[Order], limits: SpendingLimits, at: datetime,
) -> None:
    """Last barrier before money can move. Raises PurchaseRefused."""
    if checkout is None:
        raise PurchaseRefused("unknown_checkout")
    if authorization is None or authorization.checkout_id != checkout.id:
        raise PurchaseRefused("not_authorized")
    if at > authorization.expires_at or at > checkout.expires_at:
        raise PurchaseRefused("expired")
    if authorization.fingerprint != checkout.fingerprint or round(authorization.amount, 2) != round(checkout.total, 2):
        raise PurchaseRefused("changed")
    # The limits or the orders may have changed since the preparation.
    if checkout.blocked or any(c.status == "blocked" for c in review(checkout, orders, limits, at)):
        raise PurchaseRefused("blocked")
