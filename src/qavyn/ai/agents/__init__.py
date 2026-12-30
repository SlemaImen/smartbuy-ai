"""Specialized agents. Each factory builds a SmolAgents agent bound to the context of one request."""

from .checkout_agent import create_checkout_agent
from .comparison_agent import create_comparison_agent
from .evaluation_agent import create_evaluation_agent
from .filtering_agent import create_filtering_agent
from .order_agent import create_order_agent
from .preference_agent import create_preference_agent
from .price_agent import create_price_agent
from .recommendation_agent import create_recommendation_agent
from .research_agent import create_research_agent
from .search_agent import create_search_agent
from .trust_agent import create_trust_agent

__all__ = [
    "create_comparison_agent", "create_evaluation_agent", "create_filtering_agent",
    "create_preference_agent", "create_recommendation_agent", "create_research_agent",
    "create_search_agent", "create_trust_agent", "create_price_agent",
    "create_checkout_agent", "create_order_agent",
]
