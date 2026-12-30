"""Contracts exchanged between the orchestrator and the specialized agents."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from qavyn.domain.entities.order import CheckoutSession, Order

AgentName = Literal[
    "preference_agent", "search_agent", "filtering_agent", "evaluation_agent",
    "comparison_agent", "research_agent", "trust_agent", "price_agent", "recommendation_agent",
    "checkout_agent", "order_agent",
]


class AgentReport(BaseModel):
    """What every agent returns. Products stay in the shared context, never in this message."""

    agent: AgentName
    status: Literal["ok", "empty", "error"] = "ok"
    summary: str = ""
    # Stable code the interface can translate, e.g. "bad_rank".
    error_code: str | None = None
    used_fallback: bool = False
    data: dict[str, Any] = Field(default_factory=dict)


class AgentEvent(BaseModel):
    """Sent live to the interface when an agent starts and when it has finished."""

    agent: AgentName | Literal["orchestrator"]
    state: Literal["start", "done"]
    # Shop or brand, when several searches run at the same time.
    label: str | None = None
    report: AgentReport | None = None


class Remark(BaseModel):
    """Something the workflow must tell the person. `key` is a translation key."""

    key: str
    values: dict[str, Any] = Field(default_factory=dict)


class Pause(BaseModel):
    """Why the workflow is waiting for the person.

    question: information is missing. validation: a change needs their agreement.
    failed: every search failed, and can be tried again.
    authorization: a purchase is ready. Only a recorded authorization continues it, never a message.
    """

    kind: Literal["question", "validation", "failed", "authorization"]
    text: str
    options: list[str] = Field(default_factory=list)


class OrchestrationPlan(BaseModel):
    """The orchestrator's decision for one message."""

    agents: list[AgentName] = Field(
        description="Agents needed, in order. Empty when no agent is needed."
    )
    ranks: list[int] = Field(
        default_factory=list, description="Ranks of the products on screen the person refers to, else empty."
    )
    question: str | None = Field(
        None, description="One short clarifying question; the turn then ends without calling agents."
    )
    options: list[str] = Field(
        default_factory=list, description="2 to 4 short answers to the question, else empty."
    )
    answer: str | None = Field(
        None, description="Short direct reply, only when no agent is needed (thanks, greeting)."
    )
    favorite_rank: int | None = Field(
        None, description="Rank to save, only if the person asks to keep or save a product."
    )
    cart_rank: int | None = Field(
        None, description="Rank to put in the cart, only if the person asks to buy, order or add a product to it."
    )
    delivery_country: str | None = Field(
        None, description="BE, FR, NL or DE, only if the person asks to remember it."
    )
    note: str | None = Field(
        None, description="Short lasting preference, only if the person asks to remember it."
    )


class ProductVerdict(BaseModel):
    """One product of a comparison. Criteria are keys such as 'price' or 'reviews'."""

    rank: int
    name: str
    advantages: list[str] = Field(default_factory=list)
    disadvantages: list[str] = Field(default_factory=list)
    unknown: list[str] = Field(default_factory=list)


class ComparisonReport(BaseModel):
    products: list[ProductVerdict]
    cheapest_rank: int
    best_score_rank: int
    best_value_rank: int | None = None
    price_gap: float = 0.0


class Highlights(BaseModel):
    """Ranks of the notable products. None when the data does not allow a conclusion."""

    best_overall: int | None = None
    best_budget: int | None = None
    best_value: int | None = None
    best_quality: int | None = None


class TrustSignal(BaseModel):
    """Our reading of the facts. `key` is a translation key without its `trust_` prefix."""

    key: str
    level: Literal["good", "caution"]
    values: dict[str, Any] = Field(default_factory=dict)


class TrustAssessment(BaseModel):
    """Everything but `signals` and `level` comes from the source as is."""

    offer_id: str
    seller: str | None = None
    seller_rating: float | None = None
    seller_reviews: int | None = None
    # availability, delivery, returns, warranty: the source's own words.
    facts: dict[str, str] = Field(default_factory=dict)
    sellers: int = 0
    rating: float | None = None
    review_count: int | None = None
    rating_counts: dict[int, int] = Field(default_factory=dict)
    signals: list[TrustSignal] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    level: Literal["good", "caution", "insufficient"] = "insufficient"
    checked_at: str = ""


class PriceAnalysis(BaseModel):
    """Recorded prices, without shipping. No forecast."""

    offer_id: str
    seller: str | None = None
    current: float | None = None
    first: float | None = None
    lowest: float | None = None
    highest: float | None = None
    change: float = 0.0
    observations: int = 0
    days: int = 0
    verdict: Literal["insufficient", "stable", "lowest", "between", "highest"] = "insufficient"
    last_seen: str | None = None
    target: float | None = None
    target_reached: bool = False
    # The price was checked again, but this seller no longer lists the product.
    seller_gone: bool = False


class Advice(BaseModel):
    """Text written by the recommendation agent, checked before it is shown."""

    text: str = Field(description="The reply shown to the person.")


class ShoppingResponse(BaseModel):
    """Structured answer the orchestrator returns to the interface."""

    text: str = ""
    options: list[str] = Field(default_factory=list)
    pause: Pause | None = None
    result: dict[str, Any] | None = None
    comparison: list[dict[str, Any]] = Field(default_factory=list)
    details_for: dict[str, Any] | None = None
    trust: TrustAssessment | None = None
    prices: PriceAnalysis | None = None
    checkout: CheckoutSession | None = None
    order: Order | None = None
    orders: list[Order] = Field(default_factory=list)
    # A product was put in the cart.
    in_cart: bool = False
    agents: list[AgentName] = Field(default_factory=list)
    error_code: str | None = None
    offline_reason: str | None = None
    reports: list[AgentReport] = Field(default_factory=list)
