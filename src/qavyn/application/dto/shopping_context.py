"""Shared workspace of one request.

Agents read their inputs from it and write their results to it. Prices, scores and links
therefore never pass through a language model, which could alter them.

It holds data only, so LangGraph can save it after each step and resume from there.
"""

from typing import Any

from pydantic import BaseModel, Field

from qavyn.application.dto.agent_result import AgentReport, ComparisonReport, PriceAnalysis, Remark, TrustAssessment
from qavyn.domain.entities.order import CheckoutSession, Order, PurchaseRequest
from qavyn.domain.entities.product import FilterResult, NormalizedProduct, ScoredProduct
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest

# Which fields of a request were given matters: saved preferences only complete the others.
_REQUESTS = ("request", "previous_request", "effective_request")


class UnknownProduct(ValueError):
    """The person or a model referred to a product that is not in the results."""


class ShoppingContext(BaseModel):
    query: str
    lang: str = "fr"
    preferences: dict[str, Any] = Field(default_factory=dict)
    # A conversation gets a written answer; a plain search does not.
    conversational: bool = False
    history: list[dict[str, str]] = Field(default_factory=list)
    previous_request: CustomerRequest | None = None
    previous_result: dict[str, Any] | None = None
    awaiting_answer: bool = False
    details_cache: dict[str, dict[str, Any]] = Field(default_factory=dict)

    # Recorded prices of the product in question, filled by the workflow for the price agent.
    price_history: list[dict[str, Any]] = Field(default_factory=list)
    price_target: float | None = None
    refresh_price: bool = False

    # What the checkout agent must prepare, from the cart page.
    purchase: PurchaseRequest | None = None

    # Written by the agents
    request: CustomerRequest | None = None
    effective_request: CustomerRequest | None = None
    ranks: list[int] = Field(default_factory=list)
    search_status: str = "error"
    search_notice: str | None = None
    found: list[NormalizedProduct] = Field(default_factory=list)
    accepted: list[FilterResult] = Field(default_factory=list)
    rejected: list[FilterResult] = Field(default_factory=list)
    ranked: list[ScoredProduct] = Field(default_factory=list)
    result: dict[str, Any] | None = None
    compared: list[dict[str, Any]] = Field(default_factory=list)
    comparison: ComparisonReport | None = None
    details_for: dict[str, Any] | None = None
    details: dict[str, Any] | None = None
    trust: TrustAssessment | None = None
    prices: PriceAnalysis | None = None
    checkout: CheckoutSession | None = None
    order: Order | None = None
    orders: list[Order] = Field(default_factory=list)
    in_cart: bool = False
    advice: str = ""
    reports: list[AgentReport] = Field(default_factory=list)
    # What the workflow changed on its own or with the person's agreement.
    remarks: list[Remark] = Field(default_factory=list)
    llm_failure: str | None = None

    def dump(self) -> dict[str, Any]:
        """JSON-ready copy, from which `model_validate` rebuilds the context."""
        data = self.model_dump(mode="json")
        for name in _REQUESTS:
            request = getattr(self, name)
            data[name] = request and request.model_dump(mode="json", exclude_unset=True)
        return data

    def next_turn(self, text: str, **changes: Any) -> "ShoppingContext":
        """Context of the person's next message in the same conversation."""
        return ShoppingContext(**{
            "query": text, "lang": self.lang, "preferences": self.preferences, "conversational": self.conversational,
            "history": self.history, "previous_request": self.request or self.previous_request,
            "previous_result": self.previous_result, "details_cache": self.details_cache, **changes,
        })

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
