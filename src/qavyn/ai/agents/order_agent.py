"""Order Management Agent: references and status of the orders. It cannot change what was bought."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import ORDER_PROMPT
from qavyn.ai.tools.order_tool import order_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "order_agent"
DESCRIPTION = "Finds the reference and status of the orders."


def create_order_agent(context: ShoppingContext, manager=None) -> RuleAgent:
    return RuleAgent(
        context,
        tool=order_tool(context, manager),
        name=NAME,
        description=DESCRIPTION,
        instructions=ORDER_PROMPT,
    )
