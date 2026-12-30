"""Product Filtering Agent: mandatory criteria, with a reason for every exclusion."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import FILTERING_PROMPT
from qavyn.ai.tools.filtering_tool import filtering_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "filtering_agent"
DESCRIPTION = "Removes offers that break a mandatory criterion and explains each exclusion."


def create_filtering_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=filtering_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=FILTERING_PROMPT,
    )
