"""Trust & Review Agent: seller, reviews, warranty and returns, with what is missing."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import trust_tool

NAME = "trust_agent"
DESCRIPTION = "Checks the seller, the reviews, the warranty and the returns of one product."


def create_trust_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, trust_tool(context))
