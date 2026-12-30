"""Goal engine: how far a product is from the wishes. Demo version: a fixed penalty per missed wish."""

from qavyn.config.core import private_core
from qavyn.domain.entities.product import GoalScore, NormalizedProduct
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

MISSED_WISH_PENALTY = 25.0


class GoalBasedAgent:
    """Keeps every product and says which wishes it misses."""

    def evaluate(self, product: NormalizedProduct, request: CustomerRequest) -> GoalScore:
        limits = request.hard_constraints
        price = product.total_price if product.total_price is not None else product.price
        budget = limits.max_budget is None or price <= limits.max_budget
        ram = None in (limits.min_ram_gb, product.ram_gb) or product.ram_gb >= limits.min_ram_gb
        storage = None in (limits.min_storage_gb, product.storage_gb) or product.storage_gb >= limits.min_storage_gb
        penalties = [0.0 if met else MISSED_WISH_PENALTY for met in (budget, ram, storage)]
        return GoalScore(
            meets_budget=budget, budget_penalty=penalties[0],
            meets_ram=ram, ram_penalty=penalties[1],
            meets_storage=storage, storage_penalty=penalties[2],
            total_penalty=sum(penalties), goal_score=100 - sum(penalties),
        )

    def evaluate_all(self, products: list[NormalizedProduct], request: CustomerRequest) -> list[GoalScore]:
        return [self.evaluate(product, request) for product in products]


globals().update(private_core("goal_engine"))
