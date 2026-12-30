"""Score eligible products with the goal-based and utility-based engines."""

from qavyn.domain.engines.goal_engine import GoalBasedAgent
from qavyn.domain.engines.utility_engine import UtilityAgent
from qavyn.domain.entities.product import FilterResult, ScoredProduct
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest


def evaluate(accepted: list[FilterResult], request: CustomerRequest) -> list[ScoredProduct]:
    products = [r.product for r in accepted]
    goals = {
        product.offer_id: goal
        for product, goal in zip(products, GoalBasedAgent().evaluate_all(products, request))
    }
    ranked = UtilityAgent().rank(accepted, request)
    for item in ranked:
        item.goal = goals[item.product.offer_id]
    return ranked
