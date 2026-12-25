"""SmartBuy AI — Dashboard (home page) with language selector."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from agents.shopping_assistant import ConversationState, Reply
from ui.components import plain, product_grid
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
    lang = lang_selector("lang_home")
    st.markdown("---")
    store = st.session_state.store
    st.markdown(f"**{t('country', lang)} :** {store.preferences().get('country', 'BE')}")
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

# ── Ask ─────────────────────────────────────────────────────────────────────

ASSISTANT_PAGE = "pages/1_Assistant_AI.py"

with st.form("ask", border=False):
    question, submit = st.columns([5, 1], vertical_alignment="bottom")
    text = question.text_input(
        t("assistant_title", lang), placeholder=t("search_placeholder", lang),
        label_visibility="collapsed",
    )
    if submit.form_submit_button("🔍", width="stretch") and text.strip():
        st.session_state.pending_prompt = text.strip()
        st.switch_page(ASSISTANT_PAGE)

# ── Feature cards ───────────────────────────────────────────────────────────

cards = [
    ("🤖", "assistant_ai", "assistant_desc", ASSISTANT_PAGE),
    ("📊", "comparison", "comparison_desc", "pages/2_Comparaison.py"),
    ("⚙️", "preferences", "preferences_desc", "pages/3_Preferences.py"),
]
for column, (icon, title, description, page) in zip(st.columns(3), cards):
    with column, st.container(border=True, height=150):
        st.page_link(page, label=f"**{t(title, lang)}**", icon=icon)
        st.caption(t(description, lang))

# ── Favorites ───────────────────────────────────────────────────────────────

favorites = store.favorites()
if favorites:
    st.subheader(t("favorites", lang))
    product_grid(favorites[:3], lang, "home_fav")

# ── Recent searches ─────────────────────────────────────────────────────────

history = store.history()
if history:
    st.subheader(t("recent_searches", lang))
    for i, search in enumerate(history):
        info, action = st.columns([5, 1])
        info.markdown(f"**{plain(search['query'][:80])}**")
        info.caption(
            f"{search['result']['total_found']} {t('results', lang)} · "
            f"{search['result']['total_eligible']} {t('eligible', lang)} · {search['date']}"
        )
        if action.button(t("review", lang), key=f"reopen_{i}", width="stretch"):
            state = ConversationState()
            state.load_result(search["result"])
            st.session_state.chat_state = state
            st.session_state.chat_log = [
                {"role": "user", "text": search["query"]},
                {"role": "assistant", "reply": Reply(
                    products=search["result"]["recommendations"], result=search["result"],
                )},
            ]
            st.session_state.current_result = search["result"]
            st.switch_page(ASSISTANT_PAGE)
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
