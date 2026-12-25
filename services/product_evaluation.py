"""Score eligible products with the goal-based and utility-based engines."""

from models.customer_request import CustomerRequest
from models.product import FilterResult, ScoredProduct
from services.goal_based_agent import GoalBasedAgent
from services.utility_agent import UtilityAgent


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
