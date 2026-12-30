"""Promotions: a search limited to reduced offers, and what is new since the same search was last made."""

import streamlit as st

from qavyn.application.use_cases.find_promotions import find_promotions
from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.products import plain
from qavyn.presentation.streamlit.components.promotions import deal_grid
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title, robot_says

lang = init_session()
store = st.session_state.store

page_title(t("nav_promotions", lang), t("promo_subtitle", lang))
with st.container(key="search-panel"), st.form("promotions", border=False), st.container(key="search-row"):
    field, button = st.columns([4, 1.4], vertical_alignment="bottom")
    query = field.text_input(
        t("search_label", lang), key="promo_query", placeholder=t("promo_placeholder", lang), icon=":material/search:",
        label_visibility="collapsed",
    ).strip()
    submitted = button.form_submit_button(t("promo_search", lang), type="primary", width="stretch")
st.caption(f":material/info: {t('trust_cost', lang)}")

if submitted and not query:
    st.warning(t("search_empty", lang), icon=":material/edit:")
elif submitted:
    country = store.preferences().get("country", "BE")
    waiting = st.empty()
    with waiting.container():
        robot_says(t("promo_wait", lang), "analyze")
        search = find_promotions(query, country)
    waiting.empty()
    if search.status not in ("live", "no_results"):
        empty_state(t(f"search_{search.status}", lang), icon="cloud_off")
        st.stop()
    # An empty answer is kept too: a promotion that comes back later is new.
    store.add_promotions(query, country, search.products)
    st.caption(t("promo_count", lang, n=len(search.products), total=search.checked))

last = store.last_promotions()
if last is None:
    empty_state(t("promo_start", lang), t("promo_start_help", lang), icon="sell")
elif not last["products"]:
    empty_state(t("promo_none", lang), t("promo_none_help", lang), icon="search_off")
else:
    st.caption(t("promo_from", lang, query=plain(last["query"][:60]), date=last["date"]))
    deal_grid(last["products"], lang, "deals")
    st.caption(t("promo_note", lang))
