"""Dashboard: the state of the person's shopping, and a way into each agent."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st

from checkout.order_manager import UNVERIFIED
from config.translations import t
from security.spending_limits import SpendingLimits
from services.cart import by_seller, grand_total
from services.shopping_stats import budget
from tools.purchase_store import PurchaseStore
from ui.components import plain, product_grid
from ui.layout import go_to, init_session, page_title
from ui.purchase import eur, tiles
from ui.search import load_past_search

# Agent, page where it works.
AGENTS = (
    ("preference_agent", "assistant", "chat"), ("search_agent", "discover", "travel_explore"),
    ("evaluation_agent", "recommendations", "recommend"), ("price_agent", "prices", "notifications"),
    ("trust_agent", "trust", "verified_user"), ("checkout_agent", "cart", "shopping_cart"),
    ("order_agent", "orders", "receipt_long"),
)

lang = init_session()
store = st.session_state.store
purchases = PurchaseStore(store.path)
orders, alerts, drops = purchases.orders(), store.alerts(), store.drops()
month = budget(orders, SpendingLimits.from_preferences(store.preferences()))
cart = by_seller(purchases.cart())

page_title(t("dash_title", lang), t("tagline", lang))
tiles([
    (t("dash_budget", lang), eur(month.left)), (t("nav_cart", lang), eur(grand_total(cart)[0])),
    (t("dash_alerts", lang), str(len(alerts))),
    (t("dash_to_follow", lang), str(sum(o.status in UNVERIFIED and not o.simulated for o in orders))),
])
for product in alerts:
    st.success(t("alert_reached", lang, name=plain(product["name"][:70])), icon=":material/notifications_active:")
for drop in drops:
    st.info(t("dash_drop", lang, name=plain(drop["product"]["name"][:70]), before=f"{drop['before']:.2f}", now=f"{drop['now']:.2f}"),
            icon=":material/trending_down:")

st.subheader(t("dash_agents", lang), anchor=False)
with st.container(key="agents", horizontal=True, gap="small"):
    for agent, page, icon in AGENTS:
        if st.button(t(agent, lang), icon=f":material/{icon}:", key=f"agent_{agent}", help=t(f"about_{agent}", lang)):
            go_to(page)

history = store.history(5)
result = st.session_state.current_result or (history[0]["result"] if history else None)
st.subheader(t("dash_recommended", lang), anchor=False)
if result and result.get("recommendations"):
    st.caption(t("reco_from", lang, query=plain(result["request"]["raw_query"][:90])))
    product_grid(result["recommendations"][:3], lang, "dash")
else:
    st.caption(t("reco_empty_help", lang))
    if st.button(t("nav_assistant", lang), type="primary", icon=":material/auto_awesome:", key="dash_start"):
        go_to("assistant")
if history:
    st.subheader(t("recent_searches", lang), anchor=False)
    with st.container(horizontal=True, gap="small", key="chips-dash"):
        for i, search in enumerate(history):
            if st.button(search["query"][:60], icon=":material/history:", key=f"dash_search_{i}"):
                load_past_search(search["result"], lang)
                go_to("assistant")
