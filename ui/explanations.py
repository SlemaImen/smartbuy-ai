"""Plain-language reasons for a recommendation, derived from the scores the agents computed."""

from typing import Any, Literal, NamedTuple

from config.translations import t

CRITERIA = ("price", "performance", "reviews", "battery", "warranty")
HIGH, LOW = 75, 30
MIN_REVIEWS = 10


class Reason(NamedTuple):
    kind: Literal["plus", "minus", "unknown"]
    text: str


def explain(product: dict[str, Any], lang: str, limit: int = 3) -> list[Reason]:
    """Return up to `limit` reasons: strengths first, then a weakness, then missing data."""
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
    tail = [reason for _, reason in weaknesses[:1]]
    if unknown:
        names = ", ".join(t(c, lang).lower() for c in unknown)
        tail.append(Reason("unknown", t("why_unknown", lang, criteria=names)))
    if not strengths:
        strengths.append((0, Reason("plus", t("why_balanced", lang))))
    room = max(limit - len(tail), 1)
    return ([reason for _, reason in strengths[:room]] + tail)[:limit]
