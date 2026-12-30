"""Product Research Agent: specs, reviews and other sellers of one product, on demand."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import RESEARCH_PROMPT
from qavyn.ai.tools.research_tool import research_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "research_agent"
DESCRIPTION = "Fetches specs, customer reviews and other sellers of one product."


def create_research_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=research_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=RESEARCH_PROMPT,
    )
