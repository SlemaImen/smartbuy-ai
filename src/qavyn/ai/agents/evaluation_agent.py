"""Product Evaluation Agent: goal penalties and utility scores."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import EVALUATION_PROMPT
from qavyn.ai.tools.evaluation_tool import evaluation_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "evaluation_agent"
DESCRIPTION = "Scores the eligible offers on price, performance and reviews, and ranks them."


def create_evaluation_agent(context: ShoppingContext) -> RuleAgent:
    return RuleAgent(
        context,
        tool=evaluation_tool(context),
        name=NAME,
        description=DESCRIPTION,
        instructions=EVALUATION_PROMPT,
    )
