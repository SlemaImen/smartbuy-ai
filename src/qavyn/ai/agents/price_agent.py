"""Price Intelligence Agent: recorded prices of one offer, checked again on request."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import PRICE_PROMPT
from qavyn.ai.tools.price_tool import price_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "price_agent"
DESCRIPTION = "Analyzes the recorded prices of one product and can check its current price."


def create_price_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=price_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=PRICE_PROMPT,
    )
