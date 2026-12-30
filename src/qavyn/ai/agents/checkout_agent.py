"""Checkout Agent: verifies and prepares a purchase. It has no tool to authorize or to buy."""

from qavyn.ai.agents.base import RuleAgent
from qavyn.ai.prompts.prompts import CHECKOUT_PROMPT
from qavyn.ai.tools.checkout_tool import checkout_tool
from qavyn.application.dto.shopping_context import ShoppingContext

NAME = "checkout_agent"
DESCRIPTION = "Checks price, stock, shipping and limits, and prepares a purchase to authorize."


def create_checkout_agent(context: ShoppingContext, manager=None) -> RuleAgent:
    return RuleAgent(
        context,
        tool=checkout_tool(context, manager),
        name=NAME,
        description=DESCRIPTION,
        instructions=CHECKOUT_PROMPT,
    )
