"""My orders: status, reference and tracking, without overstating what is known."""

import streamlit as st

from qavyn.application.use_cases.manage_orders import UNVERIFIED, OrderManager
from qavyn.application.workflows.purchase_workflow import PurchaseWorkflow
from qavyn.config.translations import t
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit.components.agent_view import LiveWork
from qavyn.presentation.streamlit.components.products import plain, safe_url
from qavyn.presentation.streamlit.components.purchase import audit_lines, order_head_html, order_links, order_message
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
store = st.session_state.store
purchases = PurchaseStore(store.path)
manager = OrderManager(purchases)
orders = manager.orders()


def declare(order_id: str, bought: bool) -> None:
    try:
        manager.declare(order_id, bought, st.session_state.get(f"ref_{order_id}", ""))
    except PurchaseRefused as exc:
        st.session_state.order_error = exc.reason


page_title(t("orders_title", lang), t("orders_subtitle", lang) if orders else "")
if error := st.session_state.pop("order_error", None):
    st.error(t(f"reason_{error}", lang))
if not orders:
    empty_state(t("orders_empty", lang), t("orders_empty_help", lang), icon="receipt_long")
    if st.button(t("nav_cart", lang), type="primary", icon=":material/shopping_cart:"):
        go_to("cart")

for i, order in enumerate(orders):
    with st.container(border=True, key=f"order-{i}"):
        st.markdown(order_head_html(order, lang), unsafe_allow_html=True)
        order_message(order, lang)
        if order.fulfillment:
            st.markdown(f"{t('fulfillment', lang)} : **{plain(order.fulfillment.replace('_', ' ').capitalize())}**")
        for link in order.tracking:
            name = plain(link.name)
            st.markdown(f"{t('tracking', lang)} : " + (f"[{name}]({link.url})" if safe_url(link.url) else name))
        with st.container(horizontal=True, gap="small", vertical_alignment="bottom"):
            order_links(order, lang)
            if manager.can_refresh(order) and st.button(t("refresh_order", lang), icon=":material/refresh:", key=f"refresh_{i}"):
                live = LiveWork(lang)
                PurchaseWorkflow(store, live.on_event).refresh(order)
                st.rerun()
        if order.status in UNVERIFIED and not order.simulated:
            with st.expander(t("tell_us", lang)):
                st.caption(t("tell_us_help", lang))
                st.text_input(t("reference_optional", lang), key=f"ref_{order.id}", max_chars=60)
                with st.container(horizontal=True, gap="small"):
                    st.button(t("bought_yes", lang), key=f"bought_{i}", on_click=declare, args=(order.id, True))
                    st.button(t("bought_no", lang), key=f"not_bought_{i}", on_click=declare, args=(order.id, False))
        with st.expander(t("audit_title", lang)):
            st.markdown(audit_lines(purchases.audit(order.checkout_id), lang))
