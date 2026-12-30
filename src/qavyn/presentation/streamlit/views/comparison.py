"""Side-by-side product comparison."""

from html import escape

import streamlit as st

from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.insights import run_agent
from qavyn.presentation.streamlit.components.products import MAX_COMPARED, comparison_view, plain, why_html
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
result = st.session_state.current_result
current = {p["offer_id"]: p for p in (result or {}).get("recommendations", [])}
available = {**current, **st.session_state.compare}


def save_selection() -> None:
    st.session_state.compare = {i: available[i] for i in st.session_state.compare_pick}
    st.session_state.compare_edited = True


page_title(t("comparison_title", lang), t("comparison_subtitle", lang))

if not available:
    empty_state(t("compare_empty", lang), t("compare_empty_help", lang), icon="compare_arrows")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")
else:
    # Until something is picked, the best products of the last search are a useful start.
    selection = list(st.session_state.compare)
    if not selection and not st.session_state.get("compare_edited"):
        selection = list(current)[:3]
    st.session_state.compare_pick = selection
    st.multiselect(
        t("select_products", lang), list(available), key="compare_pick", max_selections=MAX_COMPARED,
        format_func=lambda i: f"{available[i]['name'][:45]} · {available[i]['total_price']:.0f} EUR",
        placeholder=t("select_products", lang), on_change=save_selection,
    )
    chosen = [available[i] for i in selection]
    if len(chosen) < 2:
        empty_state(t("min_2_products", lang), icon="compare_arrows")
    else:
        same_search = all(p["score"] == current.get(p["offer_id"], {}).get("score") for p in chosen)
        comparison_view(chosen, lang, same_search)
        pages = st.session_state.setdefault("details_cache", {})
        unread = [p for p in chosen if p["offer_id"] not in pages and p.get("detail_token")]
        if unread:
            st.caption(t("compare_complete_help", lang))
            if st.button(t("compare_complete", lang, n=len(unread)), icon=":material/verified_user:", key="complete"):
                done = [run_agent(p, "trust_agent", lang).trust for p in unread]
                if any(done):
                    st.rerun()

        if st.button(t("save_comparison", lang), icon=":material/bookmark_add:", type="primary", key="save_comparison"):
            st.session_state.store.add_comparison(chosen)
            st.toast(t("comparison_saved", lang), icon=":material/check_circle:")

        st.subheader(t("compare_why", lang), anchor=False)
        for column, product in zip(st.columns(len(chosen)), chosen):
            column.markdown(
                f'<div class="compare-why"><strong>{escape(product["name"])}</strong>{why_html(product, lang)}</div>',
                unsafe_allow_html=True,
            )

        st.subheader(t("tradeoffs", lang), anchor=False)
        cheapest = min(chosen, key=lambda p: p["total_price"])
        cards = [(t("best_price", lang), cheapest, f"{cheapest['total_price']:.2f} EUR")]
        if same_search:
            best = max(chosen, key=lambda p: p["score"])
            cards.append((t("best_score_label", lang), best, f"{best['score']:.0f}/100"))
        for index, (column, (label, product, value)) in enumerate(zip(st.columns(2), cards)):
            with column, st.container(border=True, key=f"tradeoff-{index}"):
                st.metric(label, value)
                st.caption(plain(product["name"]))
