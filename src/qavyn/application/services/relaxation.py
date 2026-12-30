"""Find the smallest change that would let some offers through when every one is excluded.

The change is only proposed: applying it is the person's decision.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel

from qavyn.domain.entities.product import FilterResult
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

MAX_BUDGET_INCREASE = 0.5
# Reason written by the filter -> criterion it comes from, in the order we would rather give up on.
_CRITERIA = {
    "Budget exceeded": "max_budget", "Storage insufficient": "min_storage_gb", "RAM insufficient": "min_ram_gb",
    "Condition mismatch": "condition", "Seller mismatch": "stores", "Brand mismatch": "brands",
}


class Relaxation(BaseModel):
    criterion: Literal["max_budget", "min_storage_gb", "min_ram_gb", "condition", "stores", "brands"]
    # New limit, or None when the criterion is dropped.
    value: float | None = None
    count: int


def propose(rejected: list[FilterResult], request: CustomerRequest) -> Relaxation | None:
    """Only offers that fail a single criterion count: one change is enough to accept them."""
    single: dict[str, list[Any]] = {}
    for item in rejected:
        if len(item.rejection_reasons) == 1:
            kind = item.rejection_reasons[0].split(":")[0]
            single.setdefault(kind, []).append(item.product)

    for reason, criterion in _CRITERIA.items():
        products = single.get(reason)
        if not products:
            continue
        if criterion == "max_budget":
            prices = [p.total_price if p.total_price is not None else p.price for p in products]
            budget = float(math.ceil(min(prices) / 10) * 10)
            if budget > request.hard_constraints.max_budget * (1 + MAX_BUDGET_INCREASE):
                continue
            return Relaxation(criterion=criterion, value=budget, count=sum(p <= budget for p in prices))
        if criterion in ("min_storage_gb", "min_ram_gb"):
            sizes = [getattr(p, criterion.removeprefix("min_")) for p in products]
            return Relaxation(criterion=criterion, value=max(sizes), count=sizes.count(max(sizes)))
        return Relaxation(criterion=criterion, count=len(products))
    return None


def relax(request: CustomerRequest, change: Relaxation) -> CustomerRequest:
    if change.criterion in ("stores", "brands"):
        return request.model_copy(update={change.criterion: []})
    value = change.value
    if value is not None and change.criterion != "max_budget":
        value = int(value)
    return request.model_copy(update={
        "hard_constraints": request.hard_constraints.model_copy(update={change.criterion: value}),
    })
