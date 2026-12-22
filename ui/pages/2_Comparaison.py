"""Product Comparison — translated, responsive."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
import pandas as pd
from ui.translations import (
    t, LANGUAGES, init_session, lang_selector, SHARED_CSS, apply_rtl,
)

st.set_page_config(page_title="Comparaison — SmartBuy", page_icon="📊", layout="wide")
lang = init_session()

st.markdown(SHARED_CSS, unsafe_allow_html=True)
st.markdown("""
<style>
.compare-header {
    background: linear-gradient(135deg, #2b6cb0, #1a365d);
    color: white; border-radius: 12px; padding: 1.3rem; margin-bottom: 1.2rem; text-align: center;
}
.compare-header h2 { margin: 0; color: white; font-size: clamp(1.2rem, 3vw, 1.6rem); }
@media (max-width: 768px) { .block-container { padding: 0.5rem !important; } }
</style>
""", unsafe_allow_html=True)
apply_rtl(lang)

with st.sidebar:
    lang = lang_selector("lang_comp")

st.markdown(f"""
<div class="compare-header">
    <h2>📊 {t('comparison_title', lang)}</h2>
    <p style="opacity:0.8;margin:0.3rem 0 0;font-size:0.85rem;">{t('comparison_subtitle', lang)}</p>
</div>
""", unsafe_allow_html=True)

result = st.session_state.get("current_result")
if not result or not result.get("recommendations"):
    st.info(t("no_results", lang))
    st.stop()

recs = result["recommendations"]

st.markdown(f"#### {t('select_products', lang)}")
options = {f"#{r['rank']} — {r['name'][:45]}": i for i, r in enumerate(recs)}
selected = st.multiselect(t("product", lang), list(options.keys()),
                           default=list(options.keys())[:min(3, len(options))],
                           label_visibility="collapsed")

if len(selected) < 2:
    st.warning(t("min_2_products", lang)); st.stop()

chosen = [recs[options[s]] for s in selected]

st.markdown(f"#### {t('side_by_side', lang)}")
cols = st.columns(len(chosen))
for col, r in zip(cols, chosen):
    with col:
        if r["rank"] == 1:
            st.markdown(f"🏆 **{t('best_choice', lang)}**")
        st.markdown(f"**#{r['rank']} — {r['name'][:35]}**")
        st.metric(t("total_price", lang), f"{r['total_price']:.2f} EUR")
        st.metric(t("score", lang), f"{r['score']:.0f} / 100")
        st.metric(t("goals_compliance", lang), f"{r.get('goal_score', 100):.0f} / 100")
        st.markdown("---")
        st.markdown(f"{t('brand', lang)} : {r.get('brand') or t('not_provided', lang)}")
        st.markdown(f"{t('seller', lang)} : {r.get('seller_name') or r.get('source', '—')}")
        if r.get("positioning"):
            st.success(r["positioning"])
        st.markdown("---")
        bd = r["breakdown"]
        for lbl, val in [(t("price", lang), bd["price"]), (t("performance", lang), bd["performance"]),
                         (t("reviews", lang), bd["reviews"]), (t("battery", lang), bd["battery"]),
                         (t("warranty", lang), bd["warranty"])]:
            st.markdown(f"{lbl}: **{val:.0f}**/100")
            st.progress(val / 100)
        st.markdown("---")
        gd = r.get("goal_detail", {})
        for lbl, ok_k, pen_k in [(t("budget", lang), "meets_budget", "budget_penalty"),
                                   (t("ram", lang), "meets_ram", "ram_penalty"),
                                   (t("storage", lang), "meets_storage", "storage_penalty")]:
            if gd.get(ok_k, True):
                st.markdown(f"✅ {lbl}")
            else:
                st.markdown(f"❌ {lbl} (-{gd.get(pen_k, 0):.0f})")
        missing = r.get("missing_data", [])
        if missing:
            st.warning(f"{t('not_provided', lang)} : {', '.join(missing)}")
        if r.get("url"):
            st.link_button(f"🔗 {t('view_offer', lang)}", r["url"])

if len(chosen) >= 2:
    st.markdown(f"#### {t('tradeoffs', lang)}")
    bp = min(chosen, key=lambda x: x["total_price"])
    bs = max(chosen, key=lambda x: x["score"])
    bg = max(chosen, key=lambda x: x.get("goal_score", 100))
    tc = st.columns(3)
    with tc[0]:
        st.markdown(f"**💰 {t('best_price', lang)}** : #{bp['rank']} — {bp['total_price']:.2f} EUR")
    with tc[1]:
        st.markdown(f"**⭐ {t('best_score_label', lang)}** : #{bs['rank']} — {bs['score']:.0f}/100")
    with tc[2]:
        st.markdown(f"**🎯 {t('best_compliance', lang)}** : #{bg['rank']} — {bg.get('goal_score', 100):.0f}/100")

st.caption(t("no_purchase", lang))
