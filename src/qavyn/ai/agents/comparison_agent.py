"""Product Comparison Agent: strengths, weaknesses and price gaps."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import COMPARISON_PROMPT
from qavyn.ai.tools.comparison_tool import comparison_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "comparison_agent"
DESCRIPTION = "Compares 2 to 4 products: advantages, disadvantages, price gap and value for money."


def create_comparison_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=comparison_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=COMPARISON_PROMPT,
    )
