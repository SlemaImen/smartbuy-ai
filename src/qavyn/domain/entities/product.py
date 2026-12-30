"""Pydantic models for products at every stage of the pipeline."""

from datetime import datetime, timezone
from pydantic import BaseModel, Field


class Product(BaseModel):
    """Raw product offer returned by an online shopping search."""

    source: str = Field(..., description="Product data source, e.g. Google Shopping")
    offer_id: str = Field(..., description="Source-specific offer identifier")
    name: str
    brand: str | None = None
    model: str | None = None
    price: float
    currency: str = "EUR"
    old_price: float | None = Field(None, description="Price before the reduction, as the seller announces it")
    condition: str | None = None
    url: str | None = None
    image_url: str | None = None
    specs: dict = Field(default_factory=dict)
    seller_name: str | None = None
    seller_rating: float | None = None
    review_count: int | None = None
    review_score: float | None = None
    shipping_cost: float | None = None
    shipping_days: int | None = None
    delivery_country: str | None = None
    warranty_months: int | None = None
    detail_token: str | None = Field(None, description="Token to fetch the full product page")
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NormalizedProduct(Product):
    """Product after normalization and deduplication."""

    ram_gb: int | None = None
    storage_gb: int | None = None
    storage_type: str | None = None
    cpu: str | None = None
    battery_hours: float | None = None
    total_price: float | None = None
    missing_fields: list[str] = Field(default_factory=list)
    duplicate_of: str | None = None


class FilterResult(BaseModel):
    """Result of the Rule-Based Agent's eligibility check."""

    product: NormalizedProduct
    eligible: bool
    rejection_reasons: list[str] = Field(default_factory=list)


class ScoreBreakdown(BaseModel):
    """Detail of the utility score calculation."""

    price_score: float = 0.0
    performance_score: float = 0.0
    reviews_score: float = 0.0
    battery_score: float = 0.0
    warranty_score: float = 0.0


class GoalScore(BaseModel):
    """Result of the Goal-Based Agent's penalty evaluation."""

    meets_budget: bool = True
    budget_penalty: float = 0.0
    meets_ram: bool = True
    ram_penalty: float = 0.0
    meets_storage: bool = True
    storage_penalty: float = 0.0
    total_penalty: float = 0.0
    goal_score: float = 100.0


class SmartValue(BaseModel):
    """Detail of the optional scoring model. None means the source gives nothing."""

    weights: dict[str, float]
    scores: dict[str, float | None]


class ScoredProduct(BaseModel):
    """Product after the Utility-Based Agent has scored it."""

    product: NormalizedProduct
    total_score: float = 0.0
    breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    goal: GoalScore = Field(default_factory=GoalScore)
    unknown_criteria: list[str] = Field(default_factory=list)
    smart: SmartValue | None = None
    rank: int = 0
    positioning: str | None = None
