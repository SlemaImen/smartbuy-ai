"""Payments. Real ones happen on the merchant's hosted page: the app never sees a card."""

import hashlib
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel

Outcome = Literal["approved", "declined", "error"]


class PaymentResult(BaseModel):
    status: Outcome
    reference: str | None = None


class SandboxPayment:
    """Simulated payment: no money, no network, no card."""

    def charge(self, amount: float, outcome: Outcome, key: str) -> PaymentResult:
        """The same key always gives the same reference, as a real provider does."""
        if amount <= 0:
            return PaymentResult(status="error")
        if outcome != "approved":
            return PaymentResult(status=outcome)
        return PaymentResult(status="approved", reference=f"SANDBOX-{hashlib.sha256(key.encode()).hexdigest()[:8].upper()}")


def hosted_url(url: str | None) -> str | None:
    """The address if it can safely receive the person's payment: HTTPS, with no embedded login."""
    try:
        parts = urlparse(url or "")
    except ValueError:
        return None
    return url if parts.scheme == "https" and parts.hostname and not parts.username else None
