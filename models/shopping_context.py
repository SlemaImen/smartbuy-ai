"""Shared workspace of one request.

Agents read their inputs from it and write their results to it. Prices, scores and links
therefore never pass through a language model, which could alter them.
"""

from dataclasses import dataclass, field
from typing import Any, Callable

from models.agent_contracts import AgentReport, ComparisonReport
from models.customer_request import CustomerRequest
from models.product import FilterResult, NormalizedProduct, ScoredProduct


class UnknownProduct(ValueError):
    """The person or a model referred to a product that is not in the results."""


@dataclass
class ShoppingContext:
    query: str
    lang: str = "fr"
    preferences: dict[str, Any] = field(default_factory=dict)
    # A conversation gets a written answer; a plain search does not.
    conversational: bool = False
    history: list[dict[str, str]] = field(default_factory=list)
    previous_request: CustomerRequest | None = None
    previous_result: dict[str, Any] | None = None
    awaiting_answer: bool = False
    details_cache: dict[str, dict[str, Any]] = field(default_factory=dict)
    on_step: Callable[[str], None] = lambda step: None

    # Written by the agents
    request: CustomerRequest | None = None
    effective_request: CustomerRequest | None = None
    ranks: list[int] = field(default_factory=list)
    search_status: str = "error"
    search_notice: str | None = None
    found: list[NormalizedProduct] = field(default_factory=list)
    accepted: list[FilterResult] = field(default_factory=list)
    rejected: list[FilterResult] = field(default_factory=list)
    ranked: list[ScoredProduct] = field(default_factory=list)
    result: dict[str, Any] | None = None
    compared: list[dict[str, Any]] = field(default_factory=list)
    comparison: ComparisonReport | None = None
    details_for: dict[str, Any] | None = None
    details: dict[str, Any] | None = None
    advice: str = ""
    reports: list[AgentReport] = field(default_factory=list)
    llm_failure: str | None = None

    def last_report(self, agent: str) -> AgentReport | None:
        return next((r for r in reversed(self.reports) if r.agent == agent), None)

    @property
    def products(self) -> list[dict[str, Any]]:
        """Products the current answer is about: the new results, else those on screen."""
        result = self.result or self.previous_result
        return result["recommendations"] if result else []

    def product(self, rank: int, products: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        products = self.products if products is None else products
        for product in products:
            if product["rank"] == rank:
                return product
        raise UnknownProduct(f"There is no product #{rank} in the current results ({len(products)} products).")
