"""Checkout Agent: verifies and prepares a purchase. It has no tool to authorize or to buy."""

from agents.base import RuleAgent
from models.shopping_context import ShoppingContext
from tools.purchase_tools import checkout_tool

NAME = "checkout_agent"
DESCRIPTION = "Checks price, stock, shipping and limits, and prepares a purchase to authorize."


def create_checkout_agent(context: ShoppingContext, manager=None) -> RuleAgent:
    return RuleAgent(context, NAME, DESCRIPTION, checkout_tool(context, manager))
