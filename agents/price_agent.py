"""Price Intelligence Agent: recorded prices of one offer, checked again on request."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import price_tool

NAME = "price_agent"
DESCRIPTION = "Analyzes the recorded prices of one product and can check its current price."


def create_price_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, price_tool(context))
