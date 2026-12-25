"""Product Search Agent: live offers, normalized and deduplicated."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import search_tool

NAME = "search_agent"
DESCRIPTION = "Searches live offers for the structured request and normalizes them."


def create_search_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, search_tool(context))
