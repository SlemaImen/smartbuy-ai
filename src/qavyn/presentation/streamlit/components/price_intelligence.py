"""What the recorded data says about prices: offers side by side, cheaper sellers and price history."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.services.price_service import analyze_prices, offer_price
from qavyn.domain.services.trust_service import find_store
from qavyn.presentation.streamlit.components.products import safe_url

OFFERS_SHOWN, TRACKED_SHOWN = 5, 3
WIDTH, HEIGHT, MARGIN = 120, 34, 5


def cheaper_sellers(products: list[dict[str, Any]], pages: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Products another seller offers for less, before shipping. Only product pages already opened are read."""
    found = []
    for product in {p["offer_id"]: p for p in products}.values():
        page = pages.get(product["offer_id"])
        if not page:
            continue
        own = find_store(product, page)
        others = [s for s in page["stores"] if s is not own and s.get("price")]
        best = min(others, key=lambda s: s["price"], default=None)
        saving = round(offer_price(product) - best["price"], 2) if best else 0
        if saving > 0:
            found.append({"product": product, "seller": best["name"], "saving": saving})
    return sorted(found, key=lambda f: -f["saving"])


def _name(product: dict[str, Any]) -> str:
    name, url = escape(product["name"]), safe_url(product.get("url"))
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{name}</a>' if url else name


def _offers_html(products: list[dict[str, Any]], lang: str) -> str:
    """One bar per offer, all measured from zero, the cheapest first."""
    offers = sorted(products, key=lambda p: p["total_price"])[:OFFERS_SHOWN]
    top = max(p["total_price"] for p in offers) or 1
    rows = ""
    for i, product in enumerate(offers):
        price = f'{product["total_price"]:.2f} EUR'
        lowest = f'<span class="badge badge-good">{escape(t("pi_cheapest", lang))}</span>' if i == 0 and len(offers) > 1 else ""
        rows += (
            f'<li title="{escape(product["name"])}: {price}"><div><span class="offer-name" dir="auto">{_name(product)}</span>{lowest}'
            f'<strong>{price}</strong></div>'
            f'<i class="offer-bar"><i style="width: {100 * product["total_price"] / top:.1f}%"></i></i></li>'
        )
    return f'<ol class="offers">{rows}</ol>'


def _savings_html(savings: list[dict[str, Any]], lang: str) -> str:
    if not savings:
        return f'<p class="note">{escape(t("pi_savings_none", lang))}</p>'
    best = savings[0]
    more = "".join(
        f'<li><span class="offer-name" dir="auto">{escape(s["product"]["name"])}</span><strong>−{s["saving"]:.2f} EUR</strong></li>' for s in savings[1:3]
    )
    text = t("pi_saving", lang, name=best["product"]["name"], seller=best["seller"] or "?")
    return f'<div class="figure">−{best["saving"]:.2f} EUR</div><p class="note">{escape(text)}</p><ul class="tracked">{more}</ul>'


def _curve(prices: list[float], label: str) -> str:
    low, spread = min(prices), (max(prices) - min(prices)) or 1
    points = [
        (MARGIN + i * (WIDTH - 2 * MARGIN) / (len(prices) - 1), HEIGHT - MARGIN - (p - low) / spread * (HEIGHT - 2 * MARGIN))
        for i, p in enumerate(prices)
    ]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    x, y = points[-1]
    return (
        f'<svg class="spark" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f'<polyline points="{path}"/><circle cx="{x:.1f}" cy="{y:.1f}" r="4"/></svg>'
    )


def _history_html(favorites: list[dict[str, Any]], lang: str) -> str:
    rows: list[str] = []
    for product in favorites:
        history = st.session_state.store.price_history(product["offer_id"], product.get("seller_name"))
        if len(history) < 2 or len(rows) == TRACKED_SHOWN:
            continue
        prices = analyze_prices(product["offer_id"], history)
        lowest = f'{t("price_low", lang)} : {prices.lowest:.2f} EUR'
        label = f'{lowest}. {t("price_high", lang)} : {prices.highest:.2f} EUR'
        rows.append(
            f'<li class="followed"><span><span class="offer-name" dir="auto">{escape(product["name"])}</span><small>{escape(lowest)}</small></span>'
            f'{_curve([p["price"] for p in history], label)}<strong>{prices.current:.2f} EUR</strong></li>'
        )
    return f'<ul class="tracked">{"".join(rows)}</ul>' if rows else f'<p class="note">{escape(t("pi_history_none", lang))}</p>'


def price_intelligence(products: list[dict[str, Any]], favorites: list[dict[str, Any]], lang: str) -> None:
    pages = st.session_state.get("details_cache", {})
    cards = [("pi_compare", _offers_html(products, lang))] if products else []
    cards.append(("pi_savings", _savings_html(cheaper_sellers([*products, *favorites], pages), lang)))
    cards.append(("pi_history", _history_html(favorites, lang)))
    body = "".join(f'<section class="insight"><h3>{escape(t(title, lang))}</h3>{html}</section>' for title, html in cards)
    st.markdown(f'<div class="insights-grid prices">{body}</div>', unsafe_allow_html=True)
