"""Trust & Review Agent: seller, reviews, warranty and returns, with what is missing."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import TRUST_PROMPT
from qavyn.ai.tools.trust_tool import trust_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "trust_agent"
DESCRIPTION = "Checks the seller, the reviews, the warranty and the returns of one product."


def create_trust_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=trust_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=TRUST_PROMPT,
    )
