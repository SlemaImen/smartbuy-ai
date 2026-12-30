"""Maximum amounts per order and per month, set by the person."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from qavyn.domain.entities.order import Check, Order, money, now

DEFAULT_PER_ORDER, DEFAULT_PER_MONTH = 500.0, 1000.0
# Money that is, or may be, spent. A link that was opened counts until the person says otherwise.
COUNTED = {"confirmed", "declared", "awaiting_payment", "redirected", "processing", "unknown"}


class SpendingLimits(BaseModel):
    per_order: float = Field(DEFAULT_PER_ORDER, gt=0)
    per_month: float = Field(DEFAULT_PER_MONTH, gt=0)

    @classmethod
    def from_preferences(cls, preferences: dict[str, Any]) -> "SpendingLimits":
        return cls(
            per_order=preferences.get("limit_order") or DEFAULT_PER_ORDER,
            per_month=preferences.get("limit_month") or DEFAULT_PER_MONTH,
        )

    def checks(self, total: float, spent: float) -> list[Check]:
        over_order = money(total) > money(self.per_order)
        over_month = money(total) + money(spent) > money(self.per_month)
        return [
            Check(key="limit_order", status="blocked" if over_order else "ok", values={"limit": f"{self.per_order:.2f}"}),
            Check(
                key="limit_month", status="blocked" if over_month else "ok",
                values={"limit": f"{self.per_month:.2f}", "spent": f"{spent:.2f}"},
            ),
        ]


def committed(orders: list[Order], simulated: bool, at: datetime | None = None) -> float:
    """Amount committed this month. Sandbox orders only count against sandbox purchases."""
    at = at or now()
    return sum(
        money(o.spent) for o in orders
        if o.status in COUNTED and o.simulated == simulated and (o.created_at.year, o.created_at.month) == (at.year, at.month)
    ) / 100
