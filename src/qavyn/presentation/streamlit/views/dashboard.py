"""Dashboard: a search, the best products found and why, their prices, and the state of the person's shopping."""

from html import escape

import streamlit as st

from qavyn.application.services.shopping_stats import budget
from qavyn.application.use_cases.manage_cart import by_seller, grand_total
from qavyn.application.use_cases.manage_orders import UNVERIFIED
from qavyn.config.translations import EXAMPLES, t
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.ai_insights import ai_insights
from qavyn.presentation.streamlit.components.mascot import robot_html
from qavyn.presentation.streamlit.components.price_intelligence import price_intelligence
from qavyn.presentation.streamlit.components.products import plain, product_grid
from qavyn.presentation.streamlit.components.promotions import deal_grid
from qavyn.presentation.streamlit.components.purchase import eur, tiles
from qavyn.presentation.streamlit.components.search import load_past_search
from qavyn.presentation.streamlit.layout import cheer, empty_state, init_session
from qavyn.presentation.streamlit.navigation import go_to
from qavyn.security.spending_limits import SpendingLimits

# Page, icon.
QUICK_ACTIONS = (
    ("assistant", "smart_toy"), ("compare", "compare_arrows"), ("prices", "favorite"), ("history", "history"),
    ("cart", "shopping_cart"),
)
LABELS = {"assistant": "quick_chat", "compare": "quick_compare", "prices": "quick_wishlist", "history": "quick_history", "cart": "quick_cart"}

lang = init_session()
user, store = session.current_user(), st.session_state.store
purchases = PurchaseStore(store.path)
orders, alerts, drops, counts = purchases.orders(), store.alerts(), store.drops(), store.counts()
month = budget(orders, SpendingLimits.from_preferences(store.preferences()))
cart, favorites, history = by_seller(purchases.cart()), store.favorites(), store.recent_searches()
result = st.session_state.current_result or (history[0]["result"] if history else None)
recommendations = (result or {}).get("recommendations", [])


def talk_about(text: str) -> None:
    st.session_state.pending_prompt = text


# ── Greeting and search ─────────────────────────────────────────────────

hello = t("welcome_name", lang, name=user.first_name) if user else t("welcome", lang)
with st.container(key="welcome"):
    words, picture = st.columns([7, 3], vertical_alignment="center")
    with words:
        st.markdown(
            f'<div class="welcome-title"><span class="eyebrow">{escape(hello)}</span><h1>{escape(t("hero_start", lang))}</h1>'
            f'<p>{escape(t("welcome_back" if history else "welcome_first", lang))}</p></div>', unsafe_allow_html=True,
        )
        with st.form("dashboard-search", border=False):
            field, button = st.columns([5, 2.6], vertical_alignment="bottom")
            query = field.text_input(
                t("search_label", lang), key="dash_query", placeholder=t("ask_placeholder", lang),
                icon=":material/search:", label_visibility="collapsed",
            )
            if button.form_submit_button(t("start_shopping", lang), type="primary", width="stretch"):
                if query.strip():
                    talk_about(query.strip())
                go_to("assistant")
        with st.container(horizontal=True, gap="small", key="chips-ideas"):
            for i, idea in enumerate(EXAMPLES[lang]):
                if st.button(idea, key=f"idea_{i}", on_click=talk_about, args=(idea,)):
                    go_to("assistant")
    picture.markdown(robot_html("medium", t("robot_alt", lang)), unsafe_allow_html=True)

if alerts:
    with cheer("alerts"):
        for product in alerts:
            st.success(t("alert_reached", lang, name=plain(product["name"][:70])), icon=":material/notifications_active:")
for drop in drops:
    st.info(t("dash_drop", lang, name=plain(drop["product"]["name"][:70]), before=f"{drop['before']:.2f}", now=f"{drop['now']:.2f}"),
            icon=":material/trending_down:")

# ── Products, reasons and prices ────────────────────────────────────────

st.subheader(t("dash_recommended", lang), anchor=False)
if recommendations:
    st.caption(t("reco_from", lang, query=plain(result["request"]["raw_query"][:90])))
    product_grid(recommendations[:3], lang, "dash")
    st.subheader(t("ins_title", lang), anchor=False)
    ai_insights(result, lang)
else:
    empty_state(t("reco_empty", lang), t("reco_empty_help", lang), icon="recommend")
    if st.button(t("nav_assistant", lang), type="primary", icon=":material/smart_toy:", key="dash_start"):
        go_to("assistant")
if recommendations or favorites:
    st.subheader(t("pi_title", lang), anchor=False)
    price_intelligence(recommendations, favorites, lang)

deals = store.last_promotions()
if deals and deals["products"]:
    fresh = [p for p in deals["products"] if p["is_new"]]
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"):
        st.subheader(t("promo_new_title" if fresh else "promo_last_title", lang), anchor=False)
        if st.button(t("see_all", lang), type="tertiary", key="see_promotions"):
            go_to("promotions")
    st.caption(t("promo_from", lang, query=plain(deals["query"][:60]), date=deals["date"]))
    deal_grid((fresh or deals["products"])[:3], lang, "dash_deals")

# ── The person's space ──────────────────────────────────────────────────

st.subheader(t("quick_actions", lang), anchor=False)
with st.container(key="quick"):
    for page, icon in QUICK_ACTIONS:
        if st.button(t(LABELS[page], lang), icon=f":material/{icon}:", key=f"quick-{page}", width="stretch"):
            go_to(page)

st.subheader(t("dash_figures", lang), anchor=False)
tiles([
    (t("stats_searches", lang), str(counts["history"])), (t("saved_products", lang), str(counts["favorites"])),
    (t("dash_budget", lang), eur(month.left)), (t("nav_cart", lang), eur(grand_total(cart)[0])),
    (t("saved_comparisons", lang), str(counts["comparisons"])), (t("nav_orders", lang), str(len(orders))),
    (t("dash_alerts", lang), str(len(alerts))),
    (t("dash_to_follow", lang), str(sum(o.status in UNVERIFIED and not o.simulated for o in orders))),
])

if favorites:
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"):
        st.subheader(t("saved_products", lang), anchor=False)
        if st.button(t("see_all", lang), type="tertiary", key="see_wishlist"):
            go_to("prices")
    product_grid(favorites[:3], lang, "dash_saved", show_rank=False)
if history:
    st.subheader(t("recent_searches", lang), anchor=False)
    with st.container(horizontal=True, gap="small", key="chips-dash"):
        for i, search in enumerate(history):
            if st.button(search["query"][:60], icon=":material/history:", key=f"dash_search_{i}"):
                load_past_search(search["result"], lang)
                go_to("assistant")
