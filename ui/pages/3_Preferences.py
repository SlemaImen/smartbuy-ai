"""User Preferences — translated."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
from config.settings import SUPPORTED_COUNTRIES
from config.scoring_weights import get_weights, CATEGORY_WEIGHTS
from ui.translations import (
    t, LANGUAGES, init_session, lang_selector, SHARED_CSS, apply_rtl,
)

st.set_page_config(page_title="Preferences — SmartBuy", page_icon="⚙️", layout="wide")
lang = init_session()

st.markdown(SHARED_CSS, unsafe_allow_html=True)
st.markdown("""
<style>
@media (max-width: 768px) { .block-container { padding: 0.5rem !important; } }
</style>
""", unsafe_allow_html=True)
apply_rtl(lang)

with st.sidebar:
    lang = lang_selector("lang_pref")

st.markdown(f"## ⚙️ {t('prefs_title', lang)}")
st.caption(t("prefs_caption", lang))

prefs = st.session_state.get("preferences", {})

st.markdown(f"### 🌍 {t('delivery_currency', lang)}")
c1, c2 = st.columns(2)
with c1:
    country = st.selectbox(t("delivery_country", lang), SUPPORTED_COUNTRIES,
                           index=SUPPORTED_COUNTRIES.index(prefs.get("country", "BE")))
with c2:
    currency = st.selectbox(t("currency", lang), ["EUR", "USD", "GBP"], index=0)

st.markdown(f"### ⚖️ {t('scoring_weights', lang)}")
st.caption(t("weights_caption", lang))
st.info(t("scoring_info", lang))

category = st.selectbox(t("category", lang), list(CATEGORY_WEIGHTS.keys()), index=0)
defaults = get_weights(category)

w_price = st.slider(f"💰 {t('total_price', lang)}", 0.0, 1.0, prefs.get("w_price", defaults["price"]), 0.05)
w_perf = st.slider(f"🚀 {t('performance', lang)}", 0.0, 1.0, prefs.get("w_performance", defaults["performance"]), 0.05)
w_reviews = st.slider(f"⭐ {t('reviews', lang)}", 0.0, 1.0, prefs.get("w_reviews", defaults["reviews"]), 0.05)
w_battery = st.slider(f"🔋 {t('battery', lang)}", 0.0, 1.0, prefs.get("w_battery", defaults["battery"]), 0.05)
w_warranty = st.slider(f"🛡️ {t('warranty', lang)}", 0.0, 1.0, prefs.get("w_warranty", defaults["warranty"]), 0.05)

total = w_price + w_perf + w_reviews + w_battery + w_warranty
if total > 0:
    norm = {
        t("price", lang): w_price / total * 100,
        t("performance", lang): w_perf / total * 100,
        t("reviews", lang): w_reviews / total * 100,
        t("battery", lang): w_battery / total * 100,
        t("warranty", lang): w_warranty / total * 100,
    }
    cols = st.columns(5)
    for col, (name, pct) in zip(cols, norm.items()):
        with col:
            st.metric(name, f"{pct:.0f}%")

st.markdown("---")

if st.button(f"💾 {t('save', lang)}", type="primary"):
    st.session_state.preferences = {
        "country": country, "currency": currency,
        "w_price": w_price, "w_performance": w_perf,
        "w_reviews": w_reviews, "w_battery": w_battery, "w_warranty": w_warranty,
    }
    st.success(t("saved_ok", lang))

if st.button(f"🔄 {t('reset', lang)}"):
    st.session_state.preferences = {
        "country": "BE", "currency": "EUR",
        "w_price": defaults["price"], "w_performance": defaults["performance"],
        "w_reviews": defaults["reviews"], "w_battery": defaults["battery"],
        "w_warranty": defaults["warranty"],
    }
    st.rerun()

st.markdown("---")
st.markdown(f"### 📖 {t('how_scoring', lang)}")

with st.expander(t("how_scoring", lang)):
    st.markdown(f"""
**{t('score', lang)}** = Σ ({t('scoring_weights', lang)} × {t('score', lang)})

| {t('category', lang)} | {t('source', lang)} |
|---------|---------|
| {t('total_price', lang)} | {t('price', lang)} + {t('delivery_country', lang)} |
| {t('performance', lang)} | CPU, {t('ram', lang)}, {t('storage', lang)}, GPU |
| {t('reviews', lang)} | {t('score', lang)}, # |
| {t('battery', lang)} | h |
| {t('warranty', lang)} | {t('warranty', lang)} |
""")
