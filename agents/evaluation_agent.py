"""Product Evaluation Agent: goal penalties and utility scores."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import evaluation_tool

NAME = "evaluation_agent"
DESCRIPTION = "Scores the eligible offers on price, performance and reviews, and ranks them."


def create_evaluation_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, evaluation_tool(context))
