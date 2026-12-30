"""Default scoring weights. Demo version: every criterion counts the same."""

from qavyn.config.core import private_core

DEFAULT_WEIGHTS = {"price": 0.2, "performance": 0.2, "reviews": 0.2, "battery": 0.2, "warranty": 0.2}


def get_weights(category: str | None = None) -> dict[str, float]:
    return DEFAULT_WEIGHTS.copy()


globals().update(private_core("ranking"))
