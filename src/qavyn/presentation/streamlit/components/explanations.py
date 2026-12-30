"""Plain-language reasons for a recommendation, derived from the scores the agents computed."""

from typing import Any, Literal, NamedTuple

from qavyn.config.translations import t

CRITERIA = ("price", "performance", "reviews", "battery", "warranty")
HIGH, LOW = 75, 30
MIN_REVIEWS = 10


class Reason(NamedTuple):
    kind: Literal["plus", "minus", "unknown"]
    text: str


def _weigh(product: dict[str, Any], lang: str) -> tuple[list[Reason], list[Reason]]:
    """Strengths and weaknesses, each with the most marked first."""
    unknown = product.get("unknown_criteria", [])
    strengths: list[tuple[float, Reason]] = []
    weaknesses: list[tuple[float, Reason]] = []

    for criterion in ("price", "performance", "battery", "warranty"):
        if criterion in unknown:
            continue
        value = product["breakdown"][criterion]
        if value >= HIGH:
            strengths.append((value, Reason("plus", t(f"why_{criterion}_high", lang))))
        elif value <= LOW:
            weaknesses.append((value, Reason("minus", t(f"why_{criterion}_low", lang))))

    rating, count = product.get("review_score"), product.get("review_count") or 0
    if rating is not None:
        if count < MIN_REVIEWS:
            weaknesses.append((LOW, Reason("minus", t("why_reviews_few", lang, n=count))))
        elif rating >= 4.3:
            strengths.append((rating * 20, Reason("plus", t("why_reviews_high", lang, rating=f"{rating:.1f}", n=count))))
        elif rating < 3.8:
            weaknesses.append((rating * 20 - HIGH, Reason("minus", t("why_reviews_low", lang, rating=f"{rating:.1f}"))))

    strengths.sort(key=lambda s: -s[0])
    weaknesses.sort(key=lambda w: w[0])
    return [r for _, r in strengths] or [Reason("plus", t("why_balanced", lang))], [r for _, r in weaknesses]


def reasons(product: dict[str, Any], lang: str) -> tuple[list[str], list[str]]:
    """Every advantage and every drawback the data supports."""
    strengths, weaknesses = _weigh(product, lang)
    return [r.text for r in strengths], [r.text for r in weaknesses]


def explain(product: dict[str, Any], lang: str, limit: int = 3) -> list[Reason]:
    """Return up to `limit` reasons: strengths first, then a weakness, then missing data."""
    strengths, weaknesses = _weigh(product, lang)
    tail = weaknesses[:1]
    if unknown := product.get("unknown_criteria", []):
        names = ", ".join(t(c, lang).lower() for c in unknown)
        tail.append(Reason("unknown", t("why_unknown", lang, criteria=names)))
    return (strengths[:max(limit - len(tail), 1)] + tail)[:limit]


def best_use(product: dict[str, Any], category: str | None, lang: str) -> str | None:
    """What the known memory and storage are enough for. None when they are not known."""
    specs = product.get("specs") or {}
    ram, storage = specs.get("ram_gb"), specs.get("storage_gb")
    if category == "laptop" and ram:
        level = "heavy" if ram >= 32 else "work" if ram >= 16 else "office" if ram >= 8 else "light"
        return t(f"use_laptop_{level}", lang, ram=ram)
    if category == "smartphone" and storage:
        level = "media" if storage >= 256 else "daily" if storage >= 128 else "light"
        return t(f"use_phone_{level}", lang, storage=storage)
    return None
