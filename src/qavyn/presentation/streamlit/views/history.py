"""Shopping history: past searches and saved comparisons."""

import streamlit as st

from qavyn.config.translations import t
from qavyn.infrastructure.persistence.repositories.memory_store import HISTORY_LIMIT
from qavyn.presentation.streamlit.components.products import plain
from qavyn.presentation.streamlit.components.search import forget_refinements, load_past_search
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
store = st.session_state.store
searches, comparisons = store.history(HISTORY_LIMIT), store.comparisons()


def open_comparison(products: list[dict]) -> None:
    st.session_state.compare = {p["offer_id"]: p for p in products}
    st.session_state.compare_edited = True


page_title(t("nav_history", lang), t("history_text", lang, n=HISTORY_LIMIT))
search_tab, comparison_tab = st.tabs([
    f"{t('searches', lang)} ({len(searches)})", f"{t('saved_comparisons', lang)} ({len(comparisons)})",
])
with search_tab:
    if not searches:
        empty_state(t("history_empty", lang), t("reco_empty_help", lang), icon="history")
        if st.button(t("start_search", lang), type="primary", icon=":material/search:", key="history_start"):
            go_to("discover")
    for i, search in enumerate(searches):
        result = search["result"]
        with st.container(border=True, key=f"recent-{i}"):
            info, results, chat = st.columns([5, 1.4, 1.4], vertical_alignment="center")
            info.markdown(f"**{plain(search['query'][:90])}**")
            info.caption(f"{result['total_eligible']} {t('eligible', lang)} / {result['total_found']} · {search['date']} UTC")
            if results.button(t("see_results", lang), key=f"open_{i}", width="stretch"):
                st.session_state.current_result = result
                st.session_state.last_query = search["query"]
                forget_refinements()
                go_to("discover")
            if chat.button(t("continue_chat", lang), key=f"talk_{i}", width="stretch"):
                load_past_search(result, lang)
                go_to("assistant")

with comparison_tab:
    if not comparisons:
        empty_state(t("comparisons_empty", lang), t("comparisons_empty_help", lang), icon="compare")
        if st.button(t("nav_compare", lang), type="primary", icon=":material/compare_arrows:", key="history_compare"):
            go_to("compare")
    for saved in comparisons:
        with st.container(border=True, key=f"recent-comparison-{saved['id']}"):
            info, again, remove = st.columns([5, 1.4, 1.4], vertical_alignment="center")
            for product in saved["products"]:
                info.markdown(f"{plain(product['name'][:70])} · **{product['total_price']:.2f} EUR**")
            info.caption(t("saved_on", lang, date=saved["date"]))
            if again.button(t("review", lang), key=f"compare_again_{saved['id']}", width="stretch"):
                open_comparison(saved["products"])
                go_to("compare")
            remove.button(
                t("remove", lang), key=f"compare_remove_{saved['id']}", width="stretch",
                on_click=store.remove_comparison, args=(saved["id"],),
            )
