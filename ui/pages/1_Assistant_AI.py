"""Conversational shopping assistant."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agents.shopping_assistant import ConversationState, ShoppingAssistant
from ui.components import (
    CRITERIA, comparison_view, details_view, localize_reason, plain, product_grid,
)
from ui.translations import SHARED_CSS, apply_rtl, init_session, lang_selector, t

CARDS_SHOWN = 3
EXAMPLES = {
    "fr": ["Laptop pour programmer, 16 Go RAM, max 1000 euros", "Smartphone pas cher, bonne batterie, max 400 euros", "Casque bluetooth pour le train"],
    "en": ["Laptop for programming, 16GB RAM, max 1000 EUR", "Cheap smartphone with good battery, max 400 EUR", "Bluetooth headphones for the train"],
    "ar": ["حاسوب محمول للبرمجة، 16 جيجا رام، أقصى 1000 يورو", "هاتف ذكي رخيص مع بطارية جيدة، أقصى 400 يورو", "سماعات bluetooth للقطار"],
    "de": ["Laptop zum Programmieren, 16GB RAM, max 1000 EUR", "Günstiges Smartphone mit gutem Akku, max 400 EUR", "Bluetooth Kopfhörer für den Zug"],
}
STEP_LABELS = {
    "thinking": "step_thinking", "analyze": "progress_analyze", "search": "progress_search",
    "filter": "progress_filter", "scoring": "progress_scoring", "details": "step_details",
}

st.set_page_config(page_title="Assistant AI — SmartBuy", page_icon="🤖", layout="wide")
lang = init_session()
st.markdown(SHARED_CSS, unsafe_allow_html=True)
apply_rtl(lang)


def reset_chat() -> None:
    st.session_state.chat_state = ConversationState()
    st.session_state.chat_log = []


def ask(text: str) -> None:
    st.session_state.pending_prompt = text


def suggestions(result: dict) -> list[str]:
    products = result["recommendations"]
    if not products:
        return []
    chips = [t("sug_cheaper", lang), t("sug_reviews", lang)]
    if any(p["specs"].get("ram_gb") for p in products):
        chips.append(t("sug_ram", lang))
    if len(products) >= 2:
        chips.append(t("sug_compare", lang))
    return chips


def chips(labels: list[str], key: str) -> None:
    for i, (column, label) in enumerate(zip(st.columns(len(labels)), labels)):
        column.button(label, key=f"{key}_{i}", on_click=ask, args=(label,), width="stretch")


def rejected_list(result: dict) -> None:
    for r in result["rejected"]:
        reasons = "; ".join(localize_reason(reason, lang) for reason in r["reasons"])
        st.markdown(f"**{plain(r['name'][:70])}** · {plain(reasons)}")


def analysis(result: dict) -> None:
    products = result["recommendations"]
    table_tab, charts_tab, rejected_tab = st.tabs(
        [t("tab_table", lang), t("tab_charts", lang), f"{t('tab_rejected', lang)} ({len(result['rejected'])})"]
    )
    with table_tab:
        rows = []
        for p in products:
            row = {
                "#": p["rank"], t("product", lang): p["name"],
                f"{t('total_price', lang)} (EUR)": p["total_price"], t("score", lang): p["score"],
            }
            for c in CRITERIA:
                row[f"{t(c, lang)} /100"] = None if c in p.get("unknown_criteria", []) else p["breakdown"][c]
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with charts_tab:
        left, right = st.columns(2)
        with left:
            st.markdown(f"**{t('multi_criteria_profile', lang)}**")
            known = [c for c in CRITERIA if any(c not in p.get("unknown_criteria", []) for p in products[:3])]
            bars = go.Figure()
            for p, color in zip(products[:3], ("#2b6cb0", "#d69e2e", "#38a169")):
                bars.add_trace(go.Bar(
                    x=[t(c, lang) for c in known],
                    y=[None if c in p.get("unknown_criteria", []) else p["breakdown"][c] for c in known],
                    name=f"#{p['rank']}", marker={"color": color},
                ))
            bars.update_layout(
                barmode="group", yaxis={"range": [0, 100]}, height=340,
                margin={"l": 40, "r": 20, "t": 20, "b": 40}, paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(bars, key="profile")
        with right:
            st.markdown(f"**{t('price_vs_score', lang)}**")
            scatter = go.Figure(go.Scatter(
                x=[p["total_price"] for p in products], y=[p["score"] for p in products],
                mode="markers+text", text=[f"#{p['rank']}" for p in products],
                textposition="top center", marker={"size": 11, "color": "#2b6cb0"},
            ))
            scatter.update_layout(
                xaxis_title=f"{t('price', lang)} (EUR)", yaxis_title=t("score", lang), height=340,
                margin={"l": 40, "r": 20, "t": 20, "b": 40}, paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(scatter, key="scatter")
    with rejected_tab:
        if not result["rejected"]:
            st.success(t("all_eligible", lang))
        rejected_list(result)


def render_reply(entry: dict, index: int, is_last: bool) -> None:
    reply = entry["reply"]
    if reply.offline_reason:
        st.caption(f"ℹ️ {t('offline_' + reply.offline_reason, lang)}")
    if reply.text:
        st.markdown(reply.text)
    if reply.comparison:
        comparison_view(reply.comparison, lang)
    elif reply.products:
        shown = len(reply.products) if entry.get("expanded") else CARDS_SHOWN
        product_grid(reply.products[:shown], lang, f"m{index}")
        hidden = len(reply.products) - shown
        if hidden > 0 and st.button(t("show_more", lang, n=hidden), key=f"more_{index}"):
            entry["expanded"] = True
            st.rerun()
    if reply.details_for:
        details_view(reply.details_for, lang)
    if not is_last:
        return
    if reply.options:
        chips(reply.options, f"opt_{index}")
        return
    if reply.result and not reply.products and reply.result["rejected"]:
        with st.expander(t("rejected_products", lang)):
            rejected_list(reply.result)
    result = st.session_state.chat_state.result
    if result and result["recommendations"]:
        if reply.products:
            with st.expander(f"📊 {t('analysis', lang)}"):
                analysis(result)
        chips(suggestions(result), f"sug_{index}")


if "chat_state" not in st.session_state:
    reset_chat()
state: ConversationState = st.session_state.chat_state
log: list[dict] = st.session_state.chat_log
# Details opened from a card and those fetched by the assistant share one cache.
state.details = st.session_state.setdefault("details_cache", {})

with st.sidebar:
    lang = lang_selector("lang_assist")
    st.button(f"➕ {t('new_chat', lang)}", on_click=reset_chat, width="stretch")

st.markdown(f"## 🤖 {t('assistant_title', lang)}")

if not log and not st.session_state.get("pending_prompt"):
    with st.chat_message("assistant"):
        st.markdown(t("chat_welcome", lang))
        chips(EXAMPLES[lang], "example")

for i, entry in enumerate(log):
    with st.chat_message(entry["role"]):
        if entry["role"] == "user":
            st.markdown(plain(entry["text"]))
        else:
            is_last = i == len(log) - 1 and not st.session_state.get("pending_prompt")
            render_reply(entry, i, is_last)

typed = st.chat_input(t("chat_input", lang))
prompt = typed or st.session_state.pop("pending_prompt", None)
if prompt:
    log.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.markdown(plain(prompt))
    with st.chat_message("assistant"):
        with st.status(t("step_thinking", lang)) as status:
            assistant = ShoppingAssistant(
                st.session_state.store,
                on_step=lambda step: status.update(label=t(STEP_LABELS[step], lang)),
            )
            reply = assistant.respond(prompt, state, lang)
    if reply.products:
        st.session_state.current_result = reply.result
    log.append({"role": "assistant", "reply": reply})
    st.rerun()

st.caption(t("no_purchase", lang))
