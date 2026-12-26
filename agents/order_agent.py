"""Order Management Agent: references and status of the orders. It cannot change what was bought."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.purchase_tools import order_tool

NAME = "order_agent"
DESCRIPTION = "Finds the reference and status of the orders."


def create_order_agent(context: ShoppingContext, manager=None) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, order_tool(context, manager))
