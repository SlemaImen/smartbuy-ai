"""Settings: shopping preferences, spending limits, ranking method and memory."""

import streamlit as st
from qavyn.config.brands import BRANDS
from qavyn.config.ranking import get_weights
from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.config.stores import STORES
from qavyn.config.translations import t
from qavyn.domain.engines.smart_value import DEFAULT_SMART_WEIGHTS
from qavyn.infrastructure import demo
from qavyn.presentation.streamlit.layout import init_session, page_title
from qavyn.security.spending_limits import SpendingLimits

lang = init_session()


page_title(t("nav_settings", lang), t("prefs_caption", lang))

store = st.session_state.store
prefs = store.preferences()
CRITERIA_ICONS = {
    "price": "sell", "performance": "speed", "reviews": "star",
    "battery": "battery_full", "warranty": "verified_user",
}


def reset_weights():
    for name, default in get_weights().items():
        st.session_state[f"w_{name}"] = default
    for name, default in DEFAULT_SMART_WEIGHTS.items():
        st.session_state[f"sv_{name}"] = default


def weight_sliders(prefix: str, defaults: dict[str, float], labels: dict[str, str]) -> dict[str, float]:
    for name, default in defaults.items():
        st.session_state.setdefault(f"{prefix}_{name}", prefs.get(f"{prefix}_{name}", default))
    total = sum(st.session_state[f"{prefix}_{name}"] for name in defaults)
    values = {}
    for name in defaults:
        slider, share = st.columns([6, 1], vertical_alignment="center", wrap=False)
        values[f"{prefix}_{name}"] = slider.slider(labels[name], 0.0, 1.0, step=0.05, key=f"{prefix}_{name}")
        share.markdown(f"**{values[f'{prefix}_{name}'] / total:.0%}**" if total else "–")
    return values


def forget_note(index: int) -> None:
    store.set_preferences({"notes": [n for i, n in enumerate(prefs["notes"]) if i != index]})


with st.container(border=True, key="panel-country"):
    st.subheader(t("prefs_shopping", lang), anchor=False)
    left, right = st.columns(2)
    country = left.selectbox(
        t("delivery_country", lang), SUPPORTED_COUNTRIES,
        index=SUPPORTED_COUNTRIES.index(prefs.get("country", "BE")),
    )
    budget = right.number_input(
        t("prefs_budget", lang), min_value=1.0, step=50.0, format="%.0f", value=prefs.get("max_budget"),
        placeholder=t("filter_any", lang), help=t("prefs_budget_help", lang),
    )
    brands = left.multiselect(
        t("prefs_brands", lang), sorted({*BRANDS, *prefs.get("brands", [])}, key=str.lower),
        default=prefs.get("brands", []), placeholder=t("filter_any", lang),
    )
    stores = right.multiselect(
        t("prefs_stores", lang), list(STORES), default=prefs.get("stores", []), placeholder=t("filter_any", lang),
    )
    st.caption(t("prefs_soft", lang))

with st.container(border=True, key="panel-limits"):
    st.subheader(t("limits_title", lang), anchor=False)
    limits = SpendingLimits.from_preferences(prefs)
    left, right = st.columns(2)
    limit_order = left.number_input(t("limit_order", lang), min_value=1.0, step=50.0, format="%.0f", value=limits.per_order)
    limit_month = right.number_input(t("limit_month", lang), min_value=1.0, step=50.0, format="%.0f", value=limits.per_month)
    st.caption(t("limits_help", lang))

with st.container(border=True, key="panel-weights"):
    st.subheader(t("scoring_weights", lang), anchor=False)
    models = ("classic", "smart")
    model = st.radio(
        t("score_model", lang), models, index=models.index(prefs.get("score_model", "classic")),
        format_func=lambda m: t(f"score_{m}", lang), captions=[t(f"score_{m}_help", lang) for m in models],
    )
    st.caption(t("weights_caption", lang))
    if model == "smart":
        weights = weight_sliders("sv", DEFAULT_SMART_WEIGHTS, {n: t(f"sv_{n}", lang) for n in DEFAULT_SMART_WEIGHTS})
    else:
        weights = weight_sliders(
            "w", get_weights(), {n: f":material/{icon}: {t(n, lang)}" for n, icon in CRITERIA_ICONS.items()},
        )
        with st.expander(t("how_scoring", lang)):
            st.markdown(t("scoring_info", lang))

with st.container(horizontal=True, key="preference-actions"):
    if st.button(t("save", lang), type="primary", icon=":material/check:", disabled=not sum(weights.values())):
        store.set_preferences({
            "country": country, "max_budget": budget, "brands": brands, "stores": stores, "score_model": model, **weights,
            "limit_order": limit_order, "limit_month": limit_month,
        })
        st.toast(t("saved_ok", lang), icon=":material/check_circle:")
    st.button(t("reset", lang), icon=":material/restart_alt:", on_click=reset_weights)

with st.container(border=True, key="panel-memory"):
    st.subheader(t("memory", lang), anchor=False)
    st.caption(t("demo_memory" if demo.enabled() else "memory_caption", lang))
    if prefs.get("notes"):
        st.markdown(f"**{t('notes', lang)}**")
        for i, note in enumerate(prefs["notes"]):
            text, action = st.columns([6, 1], vertical_alignment="center", wrap=False)
            text.text(f"• {note}")
            action.button("", icon=":material/close:", key=f"note_{i}", help=t("forget_note", lang), on_click=forget_note, args=(i,))
    confirmed = st.checkbox(t("clear_confirm", lang))
    if st.button(t("clear_memory", lang), icon=":material/delete:", disabled=not confirmed):
        store.clear_all()
        store.set_preferences({"lang": lang})
        for key in [k for k in st.session_state if str(k).startswith(("w_", "sv_", "chat_", "target_", "home_", "qty_", "last_order", "checkout_"))]:
            del st.session_state[key]
        st.session_state.current_result = None
        st.session_state.compare = {}
        st.success(t("memory_cleared", lang))
