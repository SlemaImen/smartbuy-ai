"""Shopping intelligence: spending, budget and price evolution, from real records only."""

import streamlit as st

from qavyn.application.services.shopping_stats import budget, favorite_brands, spending
from qavyn.config.translations import t
from qavyn.domain.services.price_service import analyze_prices
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit.components.insights import CHART_COLORS, price_view
from qavyn.presentation.streamlit.components.products import plain
from qavyn.presentation.streamlit.components.purchase import eur, tiles
from qavyn.presentation.streamlit.layout import init_session, page_title
from qavyn.security.spending_limits import SpendingLimits

lang = init_session()
store = st.session_state.store
orders = PurchaseStore(store.path).orders()
history = store.history(20)
spent, month = spending(orders), budget(orders, SpendingLimits.from_preferences(store.preferences()))

page_title(t("stats_title", lang), t("stats_subtitle", lang))
tiles([
    (t("stats_spent", lang), eur(spent.total)), (t("stats_orders", lang), str(spent.orders)),
    (t("stats_average", lang), eur(spent.average)), (t("stats_searches", lang), str(len(history))),
])
if spent.declared:
    st.caption(t("stats_declared", lang, amount=f"{spent.declared:.2f}"))

with st.container(border=True, key="panel-budget"):
    st.subheader(t("stats_budget", lang), anchor=False)
    st.progress(month.share, text=t("stats_budget_text", lang, used=f"{month.committed:.2f}", limit=f"{month.limit:.2f}"))
    st.caption(t("stats_budget_help", lang))

with st.container(border=True, key="panel-spending"):
    st.subheader(t("stats_by_month", lang), anchor=False)
    if not spent.orders:
        st.caption(t("stats_no_orders", lang))
    else:
        import plotly.graph_objects as go  # slow to import

        bars = go.Figure(go.Bar(
            x=list(spent.by_month), y=list(spent.by_month.values()), marker={"color": CHART_COLORS[0], "cornerradius": 4},
            text=[f"{v:.0f} €" for v in spent.by_month.values()], textposition="outside", cliponaxis=False,
            hovertemplate="%{x}<br><b>%{y:.2f} EUR</b><extra></extra>", width=min(0.12 * len(spent.by_month), 0.5),
        ))
        bars.update_layout(
            height=260, margin={"l": 10, "r": 10, "t": 30, "b": 10}, xaxis={"type": "category"},
            yaxis={"visible": False}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(bars, key="by_month", config={"displayModeBar": False})
        st.markdown(f"**{t('stats_by_merchant', lang)}**")
        st.markdown("\n".join(f"- {plain(name)} : {eur(amount)}" for name, amount in spent.by_merchant.items()))

with st.container(border=True, key="panel-evolution"):
    st.subheader(t("stats_prices", lang), anchor=False)
    followed = {p["offer_id"]: p for p in store.favorites()}
    if not followed:
        st.caption(t("no_favorites", lang))
    else:
        picked = st.selectbox(t("product", lang), list(followed), format_func=lambda i: followed[i]["name"][:70], key="stats_product")
        points = store.price_history(picked, followed[picked].get("seller_name"))
        price_view(analyze_prices(picked, points, store.target(picked)), points, lang, "stats")

brands = favorite_brands(history)
if brands:
    with st.container(border=True, key="panel-brands"):
        st.subheader(t("stats_brands", lang), anchor=False)
        st.markdown("\n".join(f"- {plain(name)} : {n}" for name, n in brands))
