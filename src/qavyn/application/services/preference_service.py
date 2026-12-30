"""Complete a request with the preferences saved by the user."""

from typing import Any

from qavyn.config.ranking import get_weights
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest, Preferences

PRIORITY_BOOST = 2.0


def usual_budget(request: CustomerRequest, preferences: dict[str, Any] | None) -> float | None:
    """The saved budget, when the request gives none."""
    return None if request.hard_constraints.max_budget else (preferences or {}).get("max_budget")


def apply_preferences(
    request: CustomerRequest, preferences: dict[str, Any] | None
) -> CustomerRequest:
    """Complete a request with saved preferences. What the user said in the request wins."""
    saved = preferences or {}
    updates: dict[str, Any] = {}

    if request.hard_constraints.delivery_country is None and saved.get("country"):
        updates["hard_constraints"] = request.hard_constraints.model_copy(
            update={"delivery_country": saved["country"]}
        )

    if "preferences" not in request.model_fields_set:
        weights = {
            name: saved.get(f"w_{name}", default) * (PRIORITY_BOOST if name in request.priorities else 1)
            for name, default in get_weights(request.category).items()
        }
        total = sum(weights.values())
        if total > 0:
            updates["preferences"] = Preferences(
                **{f"priority_{name}": weight / total for name, weight in weights.items()}
            )
    return request.model_copy(update=updates)
