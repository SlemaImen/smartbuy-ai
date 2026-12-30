"""Cart and checkout: totals by seller, verification, then the explicit authorization."""

import streamlit as st

from qavyn.application.use_cases.manage_cart import by_seller, grand_total
from qavyn.application.workflows.purchase_workflow import PurchaseWorkflow
from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.config.translations import t
from qavyn.domain.entities.order import MAX_QUANTITY, CartItem, PurchaseRequest
from qavyn.domain.policies.purchase_policy import PurchaseRefused
from qavyn.infrastructure import demo
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit.components.agent_view import LiveWork
from qavyn.presentation.streamlit.components.products import image_html, plain
from qavyn.presentation.streamlit.components.purchase import amounts_html, checks_html, eur, mode_banner, order_head_html, order_links, order_message
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

OUTCOMES = ("approved", "declined", "error")

lang = init_session()
store = st.session_state.store
purchases = PurchaseStore(store.path)
prefs = store.preferences()


def change_quantity(offer_id: str) -> None:
    purchases.set_quantity(offer_id, st.session_state[f"qty_{offer_id}"])


def remove(offer_id: str) -> None:
    purchases.remove(offer_id)
    st.session_state.pop(f"qty_{offer_id}", None)


def cancel_checkout() -> None:
    PurchaseWorkflow(store).give_up()
    st.session_state.pop("checkout_blocked", None)


def item_row(item: CartItem) -> None:
    picture, info, quantity, action = st.columns([1, 4, 2, 1], vertical_alignment="center")
    picture.markdown(image_html(item.image_url, item.name, lang), unsafe_allow_html=True)
    info.markdown(f"**{plain(item.name)}**")
    info.caption(f"{eur(item.unit_price)} · {t('line_total', lang)} {eur(item.subtotal)}")
    st.session_state.setdefault(f"qty_{item.offer_id}", item.quantity)
    quantity.number_input(
        t("quantity", lang), 1, MAX_QUANTITY, key=f"qty_{item.offer_id}", on_change=change_quantity, args=(item.offer_id,),
    )
    action.button("", icon=":material/delete:", key=f"remove_{item.offer_id}", help=t("remove", lang), on_click=remove, args=(item.offer_id,))


def show_order() -> None:
    order = purchases.order(st.session_state.last_order)
    if order is None:
        return
    with st.container(border=True, key="panel-order-done"):
        st.markdown(order_head_html(order, lang), unsafe_allow_html=True)
        order_message(order, lang)
        with st.container(horizontal=True, gap="small"):
            order_links(order, lang)
            if st.button(t("nav_orders", lang), icon=":material/receipt_long:", key="see_orders"):
                go_to("orders")


def review(checkout, waiting: bool) -> None:
    """The exact purchase, and the only button that can authorize it."""
    with st.container(border=True, key="panel-checkout"):
        st.subheader(t("checkout_title", lang, merchant=checkout.merchant), anchor=False)
        mode_banner(checkout.mode, lang)
        st.markdown(amounts_html(checkout, lang) + checks_html(checkout.checks, lang), unsafe_allow_html=True)
        if not waiting:
            st.error(t("checkout_blocked", lang), icon=":material/block:")
            st.button(t("close", lang), key="close_blocked", on_click=cancel_checkout)
            return
        st.caption(t("checkout_expires", lang, time=f"{checkout.expires_at:%H:%M}"))
        amount = f"{checkout.total:.2f}"
        agreed = st.checkbox(t("authorize_check", lang, amount=amount, merchant=checkout.merchant), key=f"agree_{checkout.id}")
        with st.container(horizontal=True, gap="small"):
            clicked = st.button(
                t(f"authorize_{checkout.mode}", lang, amount=amount), type="primary", icon=":material/lock_open:",
                disabled=not agreed, key="authorize",
            )
            st.button(t("cancel", lang), key="cancel_checkout", on_click=cancel_checkout)
        if clicked:
            live = LiveWork(lang)
            try:
                order = PurchaseWorkflow(store, live.on_event).authorize(checkout)
                st.session_state.last_order = order.id
            except PurchaseRefused as exc:
                cancel_checkout()
                st.session_state.purchase_error = exc.reason
            st.rerun()


page_title(t("cart_title", lang), t("cart_subtitle", lang))
items = purchases.cart()
if error := st.session_state.pop("purchase_error", None):
    st.error(t(f"reason_{error}", lang), icon=":material/block:")
if "last_order" in st.session_state:
    show_order()

pending = PurchaseWorkflow(store).pending()
in_cart = {i.offer_id: i.quantity for i in items}
if pending and any(in_cart.get(i.offer_id) != i.quantity for i in pending.context.checkout.items):
    # The cart changed: what was prepared is no longer what the person wants.
    cancel_checkout()
    pending = None

if not items:
    if "last_order" not in st.session_state:
        empty_state(t("cart_empty", lang), t("cart_empty_help", lang), icon="shopping_cart")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")
elif pending:
    review(pending.context.checkout, waiting=True)
else:
    if blocked := st.session_state.get("checkout_blocked"):
        review(blocked, waiting=False)
    groups = by_seller(items)
    with st.container(border=True, key="panel-delivery"):
        choices = ("sandbox",) if demo.enabled() else ("sandbox", "real")
        kind = st.radio(
            t("purchase_mode", lang), choices, index=int(bool(prefs.get("purchase_real")) and len(choices) > 1), horizontal=True, key="purchase_mode",
            format_func=lambda c: t(f"purchase_{c}", lang), captions=[t(f"purchase_{c}_help", lang) for c in choices],
        )
        left, middle, right = st.columns(3)
        usual = prefs.get("country", "BE")
        country = left.selectbox(t("delivery_country", lang), SUPPORTED_COUNTRIES, index=SUPPORTED_COUNTRIES.index(usual), key="ship_country")
        postal = middle.text_input(t("postal_code", lang), value=prefs.get("postal_code", ""), max_chars=8, key="ship_postal")
        outcome = right.selectbox(
            t("sandbox_outcome", lang), OUTCOMES, format_func=lambda o: t(f"outcome_{o}", lang), key="sandbox_outcome",
        ) if kind == "sandbox" else "approved"
    for n, group in enumerate(groups):
        with st.container(border=True, key=f"panel-seller-{n}"):
            st.subheader(plain(group.seller), anchor=False)
            for item in group.items:
                item_row(item)
            shipping = t("not_provided", lang) if group.shipping is None else eur(group.shipping)
            st.markdown(
                f"{t('subtotal', lang)} : **{eur(group.subtotal)}** · {t('shipping', lang)} : {shipping} · "
                f"{t('estimated', lang)} : **{eur(group.total)}**"
            )
            if kind == "real":
                st.caption(t("prepare_cost", lang))
            if st.button(t("prepare", lang), type="primary", icon=":material/fact_check:", key=f"prepare_{n}"):
                store.set_preferences({"purchase_real": kind == "real", "postal_code": postal.strip()})
                st.session_state.pop("last_order", None)
                st.session_state.pop("checkout_blocked", None)
                live = LiveWork(lang)
                response = PurchaseWorkflow(store, live.on_event).prepare(PurchaseRequest(
                    items=group.items, sandbox=kind == "sandbox", country=country, postal_code=postal, outcome=outcome,
                ), lang)
                if response.error_code:
                    st.session_state.purchase_error = response.error_code
                elif response.pause is None:
                    st.session_state.checkout_blocked = response.checkout
                st.rerun()
    total, complete = grand_total(groups)
    st.metric(t("cart_total", lang), eur(total), help=t("cart_total_help", lang))
    if not complete:
        st.caption(t("shipping_missing", lang))
