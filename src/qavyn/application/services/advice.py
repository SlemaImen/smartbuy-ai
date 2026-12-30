"""Written answers: templates used without a language model, and checks of what a model writes."""

import re
from typing import Any

from qavyn.application.dto.agent_result import ComparisonReport, PriceAnalysis
from qavyn.config.translations import t
from qavyn.domain.entities.order import Order

_MONEY = r"\d+(?:[ \u00a0\u202f.,]\d{3})*(?:[.,]\d{1,2})?"
_PRICE = re.compile(rf"({_MONEY})\s*(?:€|EUR\b|euros?\b)|(?:€|EUR)\s*({_MONEY})", re.I)
PRICE_TOLERANCE = 1.0


def search_text(result: dict[str, Any], lang: str) -> str:
    products = result["recommendations"]
    if not products:
        if result["search_status"] != "live":
            return t(f"search_{result['search_status']}", lang)
        return t("no_eligible", lang, n=len(result["rejected"])) + " " + t("chat_relax", lang)
    top = products[0]
    text = t(
        "chat_found", lang, eligible=len(products), found=result["total_found"],
        name=re.sub(r"[][*_`<>!$]", " ", top["name"]), price=f"{top['total_price']:.2f}", score=f"{top['score']:.0f}",
    )
    cheapest = min(products, key=lambda p: p["total_price"])
    if cheapest["rank"] != 1:
        text += " " + t(
            "chat_cheapest", lang, rank=cheapest["rank"], price=f"{cheapest['total_price']:.2f}"
        )
    return text


def comparison_text(report: ComparisonReport, products: list[dict[str, Any]], lang: str) -> str:
    cheapest = next(p for p in products if p["rank"] == report.cheapest_rank)
    return t(
        "chat_compare", lang, best=report.best_score_rank, cheapest=report.cheapest_rank,
        price=f"{cheapest['total_price']:.2f}",
    )


def price_text(prices: PriceAnalysis, lang: str) -> str:
    if not prices.observations:
        return t("price_none", lang)
    return t(
        f"price_{prices.verdict}", lang, n=prices.observations, current=f"{prices.current:.2f}",
        lowest=f"{prices.lowest:.2f}", highest=f"{prices.highest:.2f}", days=prices.days,
    )


def orders_text(orders: list[Order], lang: str) -> str:
    if not orders:
        return t("chat_no_order", lang)
    last = orders[0]
    return t(
        "chat_orders", lang, n=len(orders), merchant=re.sub(r"[][*_`<>!$]", " ", last.merchant),
        amount=f"{last.spent:.2f}", status=t(f"order_{last.status}", lang).lower(),
    ) + (" " + t("chat_order_sandbox", lang) if last.simulated else "")


def _amount(text: str) -> float:
    compact = re.sub(r"[ \u00a0\u202f]", "", text)
    if decimals := re.search(r"[.,](\d{1,2})$", compact):
        whole = re.sub(r"[.,]", "", compact[:decimals.start()])
        return float(f"{whole}.{decimals.group(1)}")
    return float(re.sub(r"[.,]", "", compact))


def _numbers(data: Any) -> list[float]:
    if isinstance(data, bool) or data is None:
        return []
    if isinstance(data, (int, float)):
        return [float(data)]
    if isinstance(data, str):
        return [_amount(m) for m in re.findall(_MONEY, data)]
    values = data.values() if isinstance(data, dict) else data
    return [number for value in values for number in _numbers(value)]


def check_advice(text: str, products: list[dict[str, Any]], amounts: Any) -> str:
    """Return the text, or raise ValueError if it cites a product or a price that does not exist.

    `amounts` holds every other sum the text may mention: budget, shipping, other sellers.
    Specs must not be part of it, or "12 GB" would make "12 EUR" acceptable.
    """
    text = text.strip()
    if not text:
        raise ValueError("The text is empty.")
    ranks = {p["rank"] for p in products}
    unknown = [n for n in re.findall(r"#(\d+)", text) if int(n) not in ranks]
    if unknown:
        raise ValueError(f"These products do not exist: {', '.join('#' + n for n in unknown)}.")
    if not products:
        return text
    prices = [p["total_price"] for p in products]
    allowed = [*_numbers(amounts), *prices, *(abs(a - b) for a in prices for b in prices)]
    for match in _PRICE.finditer(text):
        amount = _amount(match.group(1) or match.group(2))
        if not any(abs(amount - known) <= PRICE_TOLERANCE for known in allowed):
            raise ValueError(f"The amount {match.group(0)} is not in the data. Use only the prices provided.")
    return text
