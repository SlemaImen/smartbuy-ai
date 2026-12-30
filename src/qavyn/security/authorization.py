"""Records the person's explicit agreement. Only the interface calls it, never an agent."""

import hmac
import uuid
from datetime import datetime, timedelta

from qavyn.domain.entities.order import Authorization, CheckoutSession
from qavyn.domain.policies.purchase_policy import AUTHORIZATION_MINUTES, PurchaseRefused
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore


class PurchaseAuthorization:
    def __init__(self, store: PurchaseStore):
        self.store = store

    def grant(self, checkout: CheckoutSession, seen: str, at: datetime) -> Authorization:
        """`seen` is the fingerprint of what was on screen when the person agreed."""
        if checkout.blocked:
            raise PurchaseRefused("blocked")
        if at > checkout.expires_at:
            raise PurchaseRefused("expired")
        if not hmac.compare_digest(seen, checkout.fingerprint):
            raise PurchaseRefused("changed")
        authorization = Authorization(
            id=uuid.uuid4().hex, checkout_id=checkout.id, fingerprint=checkout.fingerprint, amount=checkout.total,
            expires_at=at + timedelta(minutes=AUTHORIZATION_MINUTES),
        )
        self.store.save_authorization(authorization)
        return authorization
