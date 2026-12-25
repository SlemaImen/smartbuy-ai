"""Product Comparison Agent: strengths, weaknesses and price gaps."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import comparison_tool

NAME = "comparison_agent"
DESCRIPTION = "Compares 2 to 4 products: advantages, disadvantages, price gap and value for money."


def create_comparison_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, comparison_tool(context))
