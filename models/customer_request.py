"""Pydantic models for parsing and validating customer requests."""

from pydantic import BaseModel, Field


class HardConstraints(BaseModel):
    """Mandatory requirements — products that fail any of these are rejected."""

    max_budget: float | None = Field(None, description="Maximum total price in EUR")
    min_ram_gb: int | None = Field(None, description="Minimum RAM in GB")
    min_storage_gb: int | None = Field(None, description="Minimum storage in GB")
    storage_type: str | None = Field(None, description="Required storage type, e.g. SSD")
    condition: str | None = Field(None, description="Required condition: new, refurbished, used")
    delivery_country: str | None = Field(None, description="ISO country code for delivery")


class Preferences(BaseModel):
    """Soft preferences — used by the Utility-Based Agent for scoring."""

    priority_price: float = Field(0.30, ge=0, le=1)
    priority_performance: float = Field(0.30, ge=0, le=1)
    priority_reviews: float = Field(0.20, ge=0, le=1)
    priority_battery: float = Field(0.10, ge=0, le=1)
    priority_warranty: float = Field(0.10, ge=0, le=1)


class CustomerRequest(BaseModel):
    """Structured representation of a customer's natural-language query."""

    raw_query: str = Field(..., description="Original user query")
    category: str = Field("laptop", description="Product category")
    hard_constraints: HardConstraints = Field(default_factory=HardConstraints)
    preferences: Preferences = Field(default_factory=Preferences)
    use_case: str | None = Field(None, description="Intended use, e.g. programming, gaming")
