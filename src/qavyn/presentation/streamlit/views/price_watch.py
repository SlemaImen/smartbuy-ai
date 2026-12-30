"""Wishlist: saved products, their recorded prices and target prices."""

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.services.price_service import analyze_prices
from qavyn.presentation.streamlit.components.insights import price_view, run_agent
from qavyn.presentation.streamlit.components.products import product_card
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
store = st.session_state.store
favorites = store.favorites()


def save_target(offer_id: str) -> None:
    store.set_target(offer_id, st.session_state[f"target_{offer_id}"])


page_title(t("nav_wishlist", lang), t("prices_subtitle", lang) if favorites else "")
if not favorites:
    empty_state(t("favorites_empty", lang), t("no_favorites", lang), icon="notifications")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")

checked = st.session_state.setdefault("price_checks", {})
ids = store.favorite_ids()
for i, product in enumerate(favorites):
    offer_id = product["offer_id"]
    left, right = st.columns([1, 2], gap="medium")
    with left:
        product_card(product, lang, f"favorites_{i}", ids, show_rank=False)
    with right, st.container(border=True, key=f"watch-{i}"):
        body = st.container()
        with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
            st.session_state.setdefault(f"target_{offer_id}", store.target(offer_id))
            st.number_input(
                f"{t('price_target', lang)} (EUR)", min_value=1.0, step=10.0, format="%.2f", key=f"target_{offer_id}",
                placeholder=t("price_no_target", lang), on_change=save_target, args=(offer_id,), width=220,
            )
            check = st.button(
                t("price_check", lang), icon=":material/refresh:", key=f"check_{i}", help=t("trust_cost", lang),
            )
        with body:
            if check:
                response = run_agent(product, "price_agent", lang, refresh=True)
                if response.prices:
                    checked[offer_id] = response.prices.seller_gone
                    st.rerun()
            history = store.price_history(offer_id, product.get("seller_name"))
            prices = analyze_prices(offer_id, history, store.target(offer_id))
            prices.seller_gone = checked.get(offer_id, False)
            price_view(prices, history, lang, str(i))
if favorites:
    st.caption(t("prices_limits", lang))
