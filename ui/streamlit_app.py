"""SmartBuy AI — Dashboard (home page) with language selector."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from ui.translations import (
    t, init_session, lang_selector, SHARED_CSS, apply_rtl,
)

st.set_page_config(
    page_title="SmartBuy AI",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

lang = init_session()

st.markdown(SHARED_CSS, unsafe_allow_html=True)
st.markdown("""
<style>
.hero {
    background: linear-gradient(135deg, #1a365d 0%, #2b6cb0 100%);
    border-radius: 16px; padding: 2rem 1.5rem; margin-bottom: 1.5rem;
    color: white; text-align: center;
}
.hero h1 { font-size: clamp(1.5rem, 4vw, 2.2rem); font-weight: 700; margin: 0; color: white; }
.hero p  { font-size: clamp(0.85rem, 2vw, 1rem); opacity: 0.85; margin-top: 0.5rem; }
</style>
""", unsafe_allow_html=True)

apply_rtl(lang)

# ── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("### 🛒 SmartBuy AI")
    st.caption("v1.0 MVP")
    lang = lang_selector("lang_home")
    st.markdown("---")
    prefs = st.session_state.preferences
    st.markdown(f"**{t('country', lang)} :** {prefs['country']}")
    st.markdown(f"**{t('currency', lang)} :** {prefs['currency']}")
    st.markdown("---")
    st.caption("Powered by Goal-Based & Utility-Based Agents")

# ── Hero ────────────────────────────────────────────────────────────────────

st.markdown(f"""
<div class="hero">
    <h1>&#128722; SmartBuy AI</h1>
    <p>{t('app_subtitle', lang)}</p>
    <p style="font-size:0.82rem;opacity:0.7;margin-top:0.6rem;">{t('app_desc', lang)}</p>
</div>
""", unsafe_allow_html=True)

# ── Feature cards ───────────────────────────────────────────────────────────

cols = st.columns(3)
cards = [
    ("🤖", t("assistant_ai", lang), t("assistant_desc", lang)),
    ("📊", t("comparison", lang), t("comparison_desc", lang)),
    ("⚙️", t("preferences", lang), t("preferences_desc", lang)),
]
for col, (icon, title, desc) in zip(cols, cards):
    with col:
        st.markdown(
            f'<div class="stat-card">'
            f'<div style="font-size:2rem;">{icon}</div>'
            f'<div style="font-weight:600;margin:0.4rem 0;">{title}</div>'
            f'<div style="font-size:0.82rem;color:#666;">{desc}</div></div>',
            unsafe_allow_html=True,
        )

st.markdown("")

# ── Recent searches ─────────────────────────────────────────────────────────

history = st.session_state.search_history
if history:
    st.subheader(t("recent_searches", lang))
    for i, h in enumerate(reversed(history[-5:])):
        c1, c2 = st.columns([5, 1])
        with c1:
            st.markdown(f"**{h['query'][:80]}**")
            st.caption(
                f"{h.get('total_found', 0)} {t('results', lang)} · "
                f"{h.get('total_eligible', 0)} {t('eligible', lang)} · "
                f"{h.get('date', '')}"
            )
        with c2:
            if st.button(t("review", lang), key=f"reopen_{i}"):
                st.session_state.current_result = h.get("result")
                st.session_state.current_query = h["query"]
                st.session_state.page_num = 0
else:
    st.info(t("no_search_yet", lang))

# ── How it works ────────────────────────────────────────────────────────────

with st.expander(t("how_it_works", lang)):
    step_header = {"fr": "Étape", "en": "Action", "ar": "خطوة", "de": "Schritt"}
    rows = ""
    for n, (u, r) in enumerate([
        ("step_describe", "step_r_describe"),
        ("step_confirm", "step_r_confirm"),
        ("step_search", "step_r_search"),
        ("step_compare", "step_r_compare"),
        ("step_decide", "step_r_decide"),
        ("step_buy", "step_r_buy"),
    ], 1):
        rows += f"| {n} | {t(u, lang)} | {t(r, lang)} |\n"
    st.markdown(
        f"| # | {step_header.get(lang, 'Step')} | SmartBuy AI |\n"
        f"|---|---|---|\n{rows}"
    )
