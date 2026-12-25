"""Product Research Agent: specs, reviews and other sellers of one product, on demand."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.shopping_tools import research_tool

NAME = "research_agent"
DESCRIPTION = "Fetches specs, customer reviews and other sellers of one product."


def create_research_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, research_tool(context))
