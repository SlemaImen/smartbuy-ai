"""Trust assessment and price history of one product, shown on their pages and in the conversation."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.application.dto.agent_result import AgentName, PriceAnalysis, ShoppingResponse, TrustAssessment
from qavyn.application.services.advice import price_text
from qavyn.application.workflows.shopping_workflow import analyze_product
from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.agent_view import LiveWork

FACTS = ("availability", "delivery", "returns", "warranty")
# The same as chartCategoricalColors in .streamlit/config.toml.
CHART_COLORS = ("#2563EB", "#D97706", "#0D9488")
SIGNAL_MARKS = {"good": "✓", "caution": "!"}
LEVEL_ICONS = {"good": "verified_user", "caution": "error", "insufficient": "help"}


def run_agent(product: dict[str, Any], agent: AgentName, lang: str, refresh: bool = False) -> ShoppingResponse:
    """Run one agent on one product, showing it at work. A failure is told to the person."""
    live = LiveWork(lang)
    cache = st.session_state.setdefault("details_cache", {})
    response = analyze_product(product, agent, st.session_state.store, cache, refresh, live.on_event)
    live.clear()
    if response.error_code:
        st.warning(t("details_unavailable", lang), icon=":material/info:")
    return response


def day(iso: str | None) -> str:
    return (iso or "")[:16].replace("T", " ")


# ── Trust ───────────────────────────────────────────────────────────────

def _block(title: str, tag: str, body: str, kind: str) -> str:
    return (
        f'<section class="trust-block {kind}"><h3>{escape(title)}<span class="badge">{escape(tag)}</span></h3>{body}</section>'
    )


def trust_html(trust: TrustAssessment, lang: str) -> str:
    facts = []
    if trust.seller_rating is not None:
        reviews = t("n_reviews", lang, n=trust.seller_reviews) if trust.seller_reviews is not None else ""
        facts.append(("seller_rating", f"★ {trust.seller_rating:.1f}/5 {reviews}".strip()))
    facts += [(name, trust.facts[name]) for name in FACTS if name in trust.facts]
    if trust.rating is not None:
        facts.append(("reviews", f"★ {trust.rating:.1f}/5 {t('n_reviews', lang, n=trust.review_count or 0)}"))
    if trust.sellers:
        facts.append(("sellers", str(trust.sellers)))
    known = "".join(f"<dt>{escape(t(f'fact_{name}', lang))}</dt><dd dir=\"auto\">{escape(text)}</dd>" for name, text in facts)
    known = f"<dl>{known}</dl>" if known else f"<p>{escape(t('trust_no_facts', lang))}</p>"
    total = sum(trust.rating_counts.values())
    if total:
        known += "".join(
            f'<div class="bar-row"><span>{stars} ★</span><i class="bar"><i style="width: {100 * n / total:.0f}%"></i></i>'
            f"<b>{n}</b></div>" for stars, n in sorted(trust.rating_counts.items(), reverse=True)
        )
    signals = "".join(
        f'<li class="signal-{s.level}"><b aria-hidden="true">{SIGNAL_MARKS[s.level]}</b>'
        f"<span>{escape(t(f'trust_{s.key}', lang, **s.values))}</span></li>" for s in trust.signals
    )
    signals = f"<ul>{signals}</ul>" if signals else f"<p>{escape(t('trust_no_signals', lang))}</p>"
    html = _block(t("trust_facts", lang), t("tag_source", lang), known, "known")
    html += _block(t("trust_signals", lang), t("tag_assessment", lang), signals, "signals")
    if trust.missing:
        names = "".join(f"<li><b aria-hidden=\"true\">?</b><span>{escape(t(f'fact_{m}', lang))}</span></li>" for m in trust.missing)
        html += _block(t("trust_missing", lang), t("not_provided", lang), f"<ul>{names}</ul>", "missing")
    return (
        f'<div class="trust-level {trust.level}">{escape(t(f"trust_level_{trust.level}", lang))}</div>'
        f'<div class="trust">{html}</div>'
        f'<p class="table-note">{escape(t("trust_note", lang, date=day(trust.checked_at)))}</p>'
    )


def trust_view(trust: TrustAssessment, lang: str) -> None:
    st.markdown(trust_html(trust, lang), unsafe_allow_html=True)


# ── Prices ──────────────────────────────────────────────────────────────

def _price_chart(history: list[dict[str, Any]], target: float | None, lang: str, key: str) -> None:
    import plotly.graph_objects as go  # slow to import

    line = go.Figure(go.Scatter(
        x=[p["date"] for p in history], y=[p["price"] for p in history], mode="lines+markers",
        line={"color": CHART_COLORS[0], "width": 2}, marker={"size": 8, "color": CHART_COLORS[0], "line": {"width": 2, "color": "#FFFFFF"}},
        hovertemplate="%{x|%d/%m/%Y %H:%M}<br><b>%{y:.2f} EUR</b><extra></extra>",
    ))
    if target:
        line.add_hline(
            y=target, line={"color": "#6B6F8D", "width": 1, "dash": "dash"},
            annotation={"text": f"{t('price_target', lang)} : {target:g} EUR"},
            annotation_position="bottom left",
        )
    line.update_layout(
        height=230, margin={"l": 10, "r": 10, "t": 20, "b": 10}, hovermode="x", showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"showgrid": False, "nticks": 5, "tickformat": "%d/%m/%y"}, yaxis={"ticksuffix": " €", "nticks": 5},
    )
    st.plotly_chart(line, key=f"chart-{key}", config={"displayModeBar": False})


def price_view(prices: PriceAnalysis, history: list[dict[str, Any]], lang: str, key: str) -> None:
    if prices.target_reached:
        st.success(t("price_target_reached", lang, price=f"{prices.current:.2f}"), icon=":material/notifications_active:")
    if prices.seller_gone:
        st.warning(t("price_seller_gone", lang), icon=":material/info:")
    if prices.observations:
        tiles = [("price_current", prices.current), ("price_low", prices.lowest), ("price_high", prices.highest)]
        st.markdown('<div class="tiles">' + "".join(
            f"<div><span>{escape(t(label, lang))}</span><strong>{value:.2f} EUR</strong></div>" for label, value in tiles
        ) + "</div>", unsafe_allow_html=True)
    st.markdown(price_text(prices, lang))
    if len(history) >= 2:
        _price_chart(history, prices.target, lang, key)
        with st.expander(t("price_records", lang)):
            st.markdown("\n".join(f"- {day(p['date'])} · {p['price']:.2f} EUR" for p in reversed(history)))
    if prices.last_seen:
        st.caption(t("price_note", lang, date=day(prices.last_seen)))
