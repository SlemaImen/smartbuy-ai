"""Trace of every purchase step. Only listed fields are kept, so a secret cannot slip in."""

import logging
from typing import Any

from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore

logger = logging.getLogger("qavyn.audit")

ALLOWED = {
    "mode", "merchant", "amount", "currency", "status", "reason", "reference", "order_id", "items",
    "quantity", "country", "blocked", "test",
}


class AuditLogger:
    def __init__(self, store: PurchaseStore):
        self.store = store

    def record(self, event: str, checkout_id: str, **data: Any) -> None:
        refused = set(data) - ALLOWED
        if refused:
            logger.warning("Fields left out of the audit log: %s", ", ".join(sorted(refused)))
        kept = {k: v for k, v in data.items() if k in ALLOWED and isinstance(v, (str, int, float, bool, type(None)))}
        self.store.add_audit(event, checkout_id, kept)
        logger.info("%s checkout=%s status=%s", event, checkout_id[:8], kept.get("status") or kept.get("reason") or "-")
