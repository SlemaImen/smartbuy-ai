"""Product Search Agent: live offers, normalized and deduplicated."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import SEARCH_PROMPT
from qavyn.ai.tools.search_tool import search_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "search_agent"
DESCRIPTION = "Searches live offers for the structured request and normalizes them."


def create_search_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=search_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=SEARCH_PROMPT,
    )
