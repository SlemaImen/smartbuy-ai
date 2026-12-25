"""Side-by-side product comparison."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st

from ui.components import comparison_view
from ui.translations import SHARED_CSS, apply_rtl, init_session, lang_selector, t

st.set_page_config(page_title="Comparaison — SmartBuy", page_icon="📊", layout="wide")
lang = init_session()
st.markdown(SHARED_CSS, unsafe_allow_html=True)
apply_rtl(lang)

with st.sidebar:
    lang = lang_selector("lang_comp")

st.markdown(f"## 📊 {t('comparison_title', lang)}")
st.caption(t("comparison_subtitle", lang))

result = st.session_state.current_result
if not result or not result["recommendations"]:
    st.info(t("no_results", lang))
    st.stop()

options = {f"#{p['rank']} — {p['name'][:45]}": p for p in result["recommendations"]}
selected = st.multiselect(
    t("select_products", lang), list(options), default=list(options)[:3], max_selections=4
)
if len(selected) < 2:
    st.warning(t("min_2_products", lang))
    st.stop()

chosen = [options[label] for label in selected]
comparison_view(chosen, lang)

st.markdown(f"#### {t('tradeoffs', lang)}")
cheapest = min(chosen, key=lambda p: p["total_price"])
best = max(chosen, key=lambda p: p["score"])
left, right = st.columns(2)
left.metric(t("best_price", lang), f"#{cheapest['rank']} · {cheapest['total_price']:.2f} EUR")
right.metric(t("best_score_label", lang), f"#{best['rank']} · {best['score']:.0f}/100")
st.caption(t("no_purchase", lang))
