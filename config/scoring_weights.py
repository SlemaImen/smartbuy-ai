"""Default scoring weights for the Utility-Based Agent."""

DEFAULT_WEIGHTS = {
    "price": 0.30,
    "performance": 0.30,
    "reviews": 0.20,
    "battery": 0.10,
    "warranty": 0.10,
}

CATEGORY_WEIGHTS = {
    "laptop": {
        "price": 0.30,
        "performance": 0.30,
        "reviews": 0.20,
        "battery": 0.10,
        "warranty": 0.10,
    },
    "smartphone": {
        "price": 0.25,
        "performance": 0.25,
        "reviews": 0.20,
        "battery": 0.15,
        "warranty": 0.15,
    },
}


def get_weights(category: str | None = None) -> dict[str, float]:
    if category and category in CATEGORY_WEIGHTS:
        return CATEGORY_WEIGHTS[category].copy()
    return DEFAULT_WEIGHTS.copy()
