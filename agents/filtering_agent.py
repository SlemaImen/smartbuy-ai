"""Product Filtering Agent: mandatory criteria, with a reason for every exclusion."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import filtering_tool

NAME = "filtering_agent"
DESCRIPTION = "Removes offers that break a mandatory criterion and explains each exclusion."


def create_filtering_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, filtering_tool(context))
