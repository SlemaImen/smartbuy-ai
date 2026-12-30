"""Helpers shared by the agent tools: the report they return and the page of one product."""

from typing import Any

from qavyn.application.dto.agent_result import AgentReport
from qavyn.application.dto.shopping_context import ShoppingContext, UnknownProduct
from qavyn.application.use_cases.research_product import ProductResearchAgent
from qavyn.infrastructure.external.serpapi.google_shopping import SerpApiError


def report(context: ShoppingContext, agent: str, **values: Any) -> str:
    """Record the report of `agent` in the context and return it as JSON."""
    result = AgentReport(agent=agent, **values)
    context.reports.append(result)
    return result.model_dump_json()


def product_page(context: ShoppingContext, agent: str, refresh: bool = False):
    """The product in question and its page, or the error report to return."""
    try:
        product = context.product(context.ranks[0] if context.ranks else 0)
        pages = {} if refresh else context.details_cache
        page = ProductResearchAgent(pages).research(product)
    except UnknownProduct as exc:
        return None, None, report(context, agent, status="error", error_code="bad_rank", summary=str(exc))
    except SerpApiError as exc:
        return None, None, report(context, agent, status="error", error_code="details_unavailable", summary=str(exc))
    context.details_cache[product["offer_id"]] = page
    return product, page, None
