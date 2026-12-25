"""User Preferences — translated."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
from config.settings import SUPPORTED_COUNTRIES
from config.scoring_weights import get_weights
from ui.translations import (
    t, init_session, lang_selector, SHARED_CSS, apply_rtl,
)

st.set_page_config(page_title="Preferences — SmartBuy", page_icon="⚙️", layout="wide")
lang = init_session()

st.markdown(SHARED_CSS, unsafe_allow_html=True)
apply_rtl(lang)

with st.sidebar:
    lang = lang_selector("lang_pref")

st.markdown(f"## ⚙️ {t('prefs_title', lang)}")
st.caption(t("prefs_caption", lang))

store = st.session_state.store
prefs = store.preferences()
WEIGHTS = {"price": "💰", "performance": "🚀", "reviews": "⭐", "battery": "🔋", "warranty": "🛡️"}


def reset_weights():
    for name, default in get_weights().items():
        st.session_state[f"w_{name}"] = default


country = st.selectbox(
    f"🌍 {t('delivery_country', lang)}", SUPPORTED_COUNTRIES,
    index=SUPPORTED_COUNTRIES.index(prefs.get("country", "BE")),
)

st.markdown(f"### ⚖️ {t('scoring_weights', lang)}")
st.caption(t("weights_caption", lang))

weights = {}
for name, default in get_weights().items():
    st.session_state.setdefault(f"w_{name}", prefs.get(f"w_{name}", default))
    weights[name] = st.slider(f"{WEIGHTS[name]} {t(name, lang)}", 0.0, 1.0, step=0.05, key=f"w_{name}")

total = sum(weights.values())
if total > 0:
    for column, (name, weight) in zip(st.columns(5), weights.items()):
        column.metric(t(name, lang), f"{weight / total:.0%}")

save, reset = st.columns(2)
if save.button(f"💾 {t('save', lang)}", type="primary", disabled=total == 0, width="stretch"):
    store.set_preferences({"country": country, **{f"w_{n}": w for n, w in weights.items()}})
    st.success(t("saved_ok", lang))
reset.button(f"🔄 {t('reset', lang)}", on_click=reset_weights, width="stretch")

st.markdown(f"### 🧠 {t('memory', lang)}")
st.caption(t("memory_caption", lang))
if prefs.get("notes"):
    st.markdown(f"**{t('notes', lang)}**")
    for note in prefs["notes"]:
        st.text(f"• {note}")
confirmed = st.checkbox(t("clear_confirm", lang))
if st.button(f"🗑️ {t('clear_memory', lang)}", disabled=not confirmed):
    store.clear_all()
    store.set_preferences({"lang": lang})
    for key in [k for k in st.session_state if k.startswith(("w_", "chat_"))]:
        del st.session_state[key]
    st.session_state.current_result = None
    st.success(t("memory_cleared", lang))

with st.expander(t("how_scoring", lang)):
    st.markdown(t("scoring_info", lang))
