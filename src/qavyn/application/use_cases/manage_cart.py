"""Cart totals, by seller. An unknown shipping cost stays unknown: it is never counted as free."""

from pydantic import BaseModel

from qavyn.domain.entities.order import CartItem, money


class SellerCart(BaseModel):
    seller: str
    items: list[CartItem]

    @property
    def subtotal(self) -> float:
        return sum(money(i.unit_price) * i.quantity for i in self.items) / 100

    @property
    def shipping(self) -> float | None:
        """Once per product. None as soon as one cost is missing."""
        costs = [i.shipping_cost for i in self.items]
        return None if None in costs else sum(map(money, costs)) / 100

    @property
    def total(self) -> float:
        return (money(self.subtotal) + money(self.shipping or 0)) / 100


def by_seller(items: list[CartItem]) -> list[SellerCart]:
    groups: dict[str, list[CartItem]] = {}
    for item in items:
        groups.setdefault(item.seller or "?", []).append(item)
    return [SellerCart(seller=seller, items=group) for seller, group in groups.items()]


def grand_total(groups: list[SellerCart]) -> tuple[float, bool]:
    """Estimated amount, and whether every shipping cost is in it."""
    return sum(money(g.total) for g in groups) / 100, all(g.shipping is not None for g in groups)
