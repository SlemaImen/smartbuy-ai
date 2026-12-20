"""Step 4b — Goal-Based Agent: evaluate products against goals with penalty scoring.

Mirrors the notebook's goal_checker concept: instead of a binary pass/fail,
each constraint violation produces a penalty proportional to how far the
product deviates from the goal. Products that meet all goals score 100;
violations reduce the score toward 0.
"""

from models.customer_request import CustomerRequest
from models.product import NormalizedProduct, GoalScore


class GoalBasedAgent:
    """Computes a goal score for each product based on constraint proximity.

    Unlike the RuleBasedAgent (hard filter), this agent keeps all products
    but quantifies *how well* each one meets the user's goals, using a
    penalty factor just like the notebook's goal_checker tool.
    """

    DEFAULT_PENALTY_FACTOR = 0.5

    def evaluate(
        self,
        product: NormalizedProduct,
        request: CustomerRequest,
        penalty_factor: float | None = None,
    ) -> GoalScore:
        pf = penalty_factor if penalty_factor is not None else self.DEFAULT_PENALTY_FACTOR
        constraints = request.hard_constraints
        score = GoalScore()

        total_price = product.total_price if product.total_price is not None else product.price

        if constraints.max_budget is not None:
            if total_price > constraints.max_budget:
                score.meets_budget = False
                overshoot = (total_price - constraints.max_budget) / constraints.max_budget
                score.budget_penalty = round(min(overshoot * pf * 100, 100), 2)

        if constraints.min_ram_gb is not None and product.ram_gb is not None:
            if product.ram_gb < constraints.min_ram_gb:
                score.meets_ram = False
                shortfall = (constraints.min_ram_gb - product.ram_gb) / constraints.min_ram_gb
                score.ram_penalty = round(min(shortfall * pf * 100, 100), 2)

        if constraints.min_storage_gb is not None and product.storage_gb is not None:
            if product.storage_gb < constraints.min_storage_gb:
                score.meets_storage = False
                shortfall = (constraints.min_storage_gb - product.storage_gb) / constraints.min_storage_gb
                score.storage_penalty = round(min(shortfall * pf * 100, 100), 2)

        score.total_penalty = round(
            score.budget_penalty + score.ram_penalty + score.storage_penalty, 2
        )
        score.goal_score = round(max(100 - score.total_penalty, 0), 2)
        return score

    def evaluate_all(
        self,
        products: list[NormalizedProduct],
        request: CustomerRequest,
        penalty_factor: float | None = None,
    ) -> list[GoalScore]:
        return [self.evaluate(p, request, penalty_factor) for p in products]
