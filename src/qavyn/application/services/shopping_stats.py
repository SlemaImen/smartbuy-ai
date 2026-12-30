"""Figures of the dashboards, from real orders and searches only. The sandbox is left out."""

from collections import Counter
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from qavyn.domain.entities.order import Order, money, now
from qavyn.security.spending_limits import SpendingLimits, committed

SPENT = {"confirmed", "declared"}


class Spending(BaseModel):
    total: float = 0.0
    orders: int = 0
    average: float = 0.0
    # Said by the person, not by a merchant.
    declared: float = 0.0
    by_month: dict[str, float] = Field(default_factory=dict)
    by_merchant: dict[str, float] = Field(default_factory=dict)


class Budget(BaseModel):
    limit: float
    committed: float

    @property
    def share(self) -> float:
        return min(self.committed / self.limit, 1.0)

    @property
    def left(self) -> float:
        return max(money(self.limit) - money(self.committed), 0) / 100


def spending(orders: list[Order]) -> Spending:
    real = [o for o in orders if o.status in SPENT and not o.simulated]
    months: Counter[str] = Counter()
    merchants: Counter[str] = Counter()
    for order in real:
        months[order.created_at.strftime("%Y-%m")] += money(order.spent)
        merchants[order.merchant] += money(order.spent)
    total = sum(months.values())
    return Spending(
        total=total / 100, orders=len(real), average=round(total / len(real)) / 100 if real else 0.0,
        declared=sum(money(o.spent) for o in real if o.status == "declared") / 100,
        by_month={m: v / 100 for m, v in sorted(months.items())},
        by_merchant={m: v / 100 for m, v in merchants.most_common()},
    )


def budget(orders: list[Order], limits: SpendingLimits, at: datetime | None = None) -> Budget:
    return Budget(limit=limits.per_month, committed=committed(orders, simulated=False, at=at))


def favorite_brands(history: list[dict[str, Any]], limit: int = 5) -> list[tuple[str, int]]:
    """Brands most often ranked first to third in past searches."""
    brands = Counter(
        p["brand"] for search in history for p in search["result"].get("recommendations", [])[:3] if p.get("brand")
    )
    return brands.most_common(limit)
