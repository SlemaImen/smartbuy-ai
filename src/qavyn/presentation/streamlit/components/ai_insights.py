"""Why the best product of a search was chosen, in a few cards. Each card needs its data: none is filled in."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.services.comparison_service import best_value
from qavyn.presentation.streamlit.components.explanations import explain, reasons


def insight_cards(result: dict[str, Any], lang: str) -> list[tuple[str, str, str, list[str]]]:
    """Icon, title, product and sentences of each card."""
    products = result["recommendations"]
    top = min(products, key=lambda p: p["rank"])
    strengths, weaknesses = reasons(top, lang)
    cards = [("why", t("ins_why", lang), top["name"], strengths[:2])]

    value_rank = best_value(products)
    value = next((p for p in products if p["rank"] == value_rank), None)
    if value:
        cards.append(("value", t("ins_value", lang), value["name"], [t("ins_value_text", lang, price=f"{value['total_price']:.2f}")]))

    budget = (result["request"].get("hard_constraints") or {}).get("max_budget")
    if budget and top["total_price"] <= budget:
        gap = budget - top["total_price"]
        texts = [t("ins_under", lang, price=f"{top['total_price']:.2f}", gap=f"{gap:.2f}", budget=f"{budget:g}")]
        if top.get("shipping_cost") is None:
            texts.append(t("ins_shipping", lang))
        cards.append(("budget", t("ins_budget", lang), top["name"], texts))

    limits = weaknesses[:2] + [r.text for r in explain(top, lang) if r.kind == "unknown"]
    if limits:
        cards.append(("limits", t("ins_tradeoff", lang), top["name"], limits))
    return cards


def ai_insights(result: dict[str, Any], lang: str) -> None:
    html = ""
    for kind, title, name, texts in insight_cards(result, lang):
        lines = "".join(f"<li>{escape(text)}</li>" for text in texts)
        html += (
            f'<section class="insight ai"><div class="insight-head"><span class="insight-icon icon-{kind}" aria-hidden="true"></span><h3>{escape(title)}</h3></div>'
            f'<p class="insight-product" dir="auto" title="{escape(name)}">{escape(name)}</p><ul>{lines}</ul></section>'
        )
    st.markdown(f'<div class="insights-grid">{html}</div>', unsafe_allow_html=True)
