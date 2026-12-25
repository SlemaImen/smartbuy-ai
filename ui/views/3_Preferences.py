"""User Preferences — translated."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
from config.settings import SUPPORTED_COUNTRIES
from config.scoring_weights import get_weights
from ui.layout import init_session, page_title
from config.translations import t

lang = init_session()


page_title(t("prefs_title", lang), t("prefs_caption", lang))

store = st.session_state.store
prefs = store.preferences()
CRITERIA_ICONS = {
    "price": "sell", "performance": "speed", "reviews": "star",
    "battery": "battery_full", "warranty": "verified_user",
}


def reset_weights():
    for name, default in get_weights().items():
        st.session_state[f"w_{name}"] = default


with st.container(border=True, key="panel-country"):
    country = st.selectbox(
        t("delivery_country", lang), SUPPORTED_COUNTRIES,
        index=SUPPORTED_COUNTRIES.index(prefs.get("country", "BE")),
    )

with st.container(border=True, key="panel-weights"):
    st.subheader(t("scoring_weights", lang), anchor=False)
    st.caption(t("weights_caption", lang))
    names = list(get_weights())
    for name, default in get_weights().items():
        st.session_state.setdefault(f"w_{name}", prefs.get(f"w_{name}", default))
    total = sum(st.session_state[f"w_{name}"] for name in names)
    weights = {}
    for name in names:
        slider, share = st.columns([6, 1], vertical_alignment="center", wrap=False)
        weights[name] = slider.slider(
            f":material/{CRITERIA_ICONS[name]}: {t(name, lang)}", 0.0, 1.0, step=0.05, key=f"w_{name}"
        )
        share.markdown(f"**{weights[name] / total:.0%}**" if total else "–")
    with st.expander(t("how_scoring", lang)):
        st.markdown(t("scoring_info", lang))

with st.container(horizontal=True, key="preference-actions"):
    if st.button(t("save", lang), type="primary", icon=":material/check:", disabled=total == 0):
        store.set_preferences({"country": country, **{f"w_{n}": w for n, w in weights.items()}})
        st.toast(t("saved_ok", lang), icon=":material/check_circle:")
    st.button(t("reset", lang), icon=":material/restart_alt:", on_click=reset_weights)

with st.container(border=True, key="panel-memory"):
    st.subheader(t("memory", lang), anchor=False)
    st.caption(t("memory_caption", lang))
    if prefs.get("notes"):
        st.markdown(f"**{t('notes', lang)}**")
        for note in prefs["notes"]:
            st.text(f"• {note}")
    confirmed = st.checkbox(t("clear_confirm", lang))
    if st.button(t("clear_memory", lang), icon=":material/delete:", disabled=not confirmed):
        store.clear_all()
        store.set_preferences({"lang": lang})
        for key in [k for k in st.session_state if k.startswith(("w_", "chat_"))]:
            del st.session_state[key]
        st.session_state.current_result = None
        st.session_state.compare = {}
        st.success(t("memory_cleared", lang))
