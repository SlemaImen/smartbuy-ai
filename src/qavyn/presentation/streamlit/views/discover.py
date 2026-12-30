"""Search page: search, filters and ranked recommendations."""

from html import escape

import streamlit as st

from qavyn.presentation.streamlit.components.products import plain, product_card, product_grid, rejected_list
from qavyn.presentation.streamlit.layout import empty_state, how_it_works, init_session, robot_says
from qavyn.presentation.streamlit.navigation import go_to
from qavyn.presentation.streamlit.components.search import (
    SORTS, continue_in_chat, example_chips, forget_refinements, refine_results, run_search, search_form, sort_products, understood_criteria,
)
from qavyn.config.translations import EXAMPLES, STEP_LABELS, t

PAGE_SIZE = 6
SKELETON = '<div class="skeleton-grid">' + '<div class="skeleton"><i></i><b></b><b></b><b></b></div>' * 3 + "</div>"

lang = init_session()
store = st.session_state.store


def show_all_reset() -> None:
    st.session_state.shown = PAGE_SIZE


def results(result: dict) -> None:
    products = result["recommendations"]
    if not products:
        if result["search_status"] != "live":
            empty_state(t(f"search_{result['search_status']}", lang), icon="cloud_off")
            return
        empty_state(t("no_eligible", lang, n=len(result["rejected"])), t("chat_relax", lang), icon="filter_alt_off")
        with st.expander(t("rejected_products", lang)):
            rejected_list(result, lang)
        return

    chips = "".join(f'<span class="badge">{escape(c)}</span>' for c in understood_criteria(result, lang))
    with st.container(key="results-bar"):
        title, order = st.columns([3, 1], vertical_alignment="bottom")
        title.markdown(
            f'<div class="results-title"><h2>{escape(result["request"]["raw_query"][:90])}</h2>'
            f'<p>{escape(t("results_count", lang, kept=len(products), found=result["total_found"]))}</p>'
            f'<div class="product-badges">{chips}</div></div>',
            unsafe_allow_html=True,
        )
        sort = order.selectbox(
            t("sort_by", lang), SORTS, key="sort", on_change=show_all_reset,
            format_func=lambda s: t(f"sort_{s}", lang),
        )

    for remark in result.get("remarks", []):
        st.caption(f":material/info: {plain(t(remark['key'], lang, **remark['values']))}")
    ordered = sort_products(refine_results(products, lang), sort)
    if not ordered:
        st.info(t("refine_none", lang), icon=":material/filter_alt_off:")
        return
    if sort == "recommended":
        product_card(ordered[0], lang, "best", store.favorite_ids(), featured=True)
        ordered = ordered[1:]
    shown = st.session_state.setdefault("shown", PAGE_SIZE)
    product_grid(ordered[:shown], lang, "results")

    with st.container(horizontal=True, horizontal_alignment="center"):
        hidden = len(ordered) - shown
        if hidden > 0 and st.button(t("show_more", lang, n=hidden), key="more"):
            st.session_state.shown = shown + PAGE_SIZE
            st.rerun()
        if st.button(t("refine_in_chat", lang), icon=":material/auto_awesome:", key="refine"):
            continue_in_chat(result, lang)
            go_to("assistant")
    if result["rejected"]:
        with st.expander(f"{t('rejected_products', lang)} ({len(result['rejected'])})"):
            st.caption(t("rejected_caption", lang))
            rejected_list(result, lang)


def recent_searches() -> None:
    history = store.history()
    if not history:
        return
    st.subheader(t("recent_searches", lang), anchor=False)
    for i, search in enumerate(history):
        with st.container(border=True, key=f"recent-{i}"):
            info, action = st.columns([5, 1], vertical_alignment="center")
            info.markdown(f"**{plain(search['query'][:80])}**")
            info.caption(
                f"{search['result']['total_found']} {t('results', lang)} · "
                f"{search['result']['total_eligible']} {t('eligible', lang)} · {search['date']}"
            )
            if action.button(t("review", lang), key=f"reopen_{i}", width="stretch"):
                st.session_state.current_result = search["result"]
                forget_refinements()
                show_all_reset()
                st.rerun()


st.markdown(
    f'<div class="hero"><h1>{escape(t("hero_title", lang))}</h1><p>{escape(t("hero_text", lang))}</p></div>',
    unsafe_allow_html=True,
)
query, filters, requested = search_form(lang)
if not st.session_state.current_result:
    example_chips(EXAMPLES[lang])

if requested and not query:
    st.warning(t("search_empty", lang), icon=":material/edit:")
elif requested:
    placeholder = st.empty()
    with placeholder.container():
        status = st.status(t("progress_analyze", lang))
        robot_says(t("search_wait", lang), "analyze")
        st.markdown(SKELETON, unsafe_allow_html=True)
        result = run_search(query, filters, lambda step: status.update(label=t(STEP_LABELS[step], lang)))
    placeholder.empty()
    st.session_state.current_result = result
    forget_refinements()
    st.session_state.sort = "recommended"
    show_all_reset()
    st.rerun()

if st.session_state.current_result:
    results(st.session_state.current_result)
else:
    favorites = store.favorites()
    if favorites:
        st.subheader(t("favorites", lang), anchor=False)
        product_grid(favorites[:3], lang, "home_favorites", show_rank=False)
    how_it_works(lang)
recent_searches()
