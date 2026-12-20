"""Streamlit interface for SmartBuy AI — with goal & utility visualization."""

import sys
import os
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from graph.shopping_workflow import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

st.set_page_config(page_title="SmartBuy AI", page_icon="🛒", layout="wide")

# --- Header ---
st.title("🛒 SmartBuy AI")
st.markdown(
    "**Goal-Based & Utility-Based Agent** — compares live offers from online retailers, "
    "evaluates them against your goals, and ranks them by multi-criteria utility scoring."
)

# --- Sidebar: search preferences ---
with st.sidebar:
    st.header("Search settings")
    penalty_info = st.expander("How scoring works")
    with penalty_info:
        st.markdown(
            "**Goal-Based Agent** checks if products meet your hard constraints "
            "(budget, RAM, storage). Violations produce a penalty score.\n\n"
            "**Utility-Based Agent** ranks eligible products on price, performance, "
            "reviews, battery and warranty using weighted multi-criteria scoring."
        )
    st.divider()
    st.caption("Powered by SerpApi Google Shopping + optional LLM")

# --- Main search ---
query = st.text_area(
    "Describe what you're looking for:",
    placeholder=(
        "Ex: Je cherche un ordinateur portable neuf pour programmer, "
        "avec au moins 16 Go de RAM, un SSD de 512 Go minimum, "
        "une bonne autonomie et un budget maximal de 1 000 €. Livraison en Belgique."
    ),
    height=100,
)

if st.button("Search", type="primary") and query.strip():
    with st.spinner("Analyzing your request and searching products..."):
        result = run_pipeline(query)

    # --- Notices ---
    if result.get("search_notice"):
        st.info(result["search_notice"])

    if result.get("message") and result["message"] != result.get("search_notice"):
        st.warning(result["message"])

    recs = result.get("recommendations", [])

    if recs:
        st.success(
            f"Found **{result['total_eligible']}** eligible products "
            f"out of **{result['total_found']}** total."
        )

        # --- Summary comparison table ---
        st.subheader("Comparison overview")
        table_data = []
        for rec in recs:
            table_data.append({
                "Rank": f"#{rec['rank']}",
                "Product": rec["name"][:60],
                "Price (EUR)": f"{rec['total_price']:.2f}",
                "Goal Score": f"{rec.get('goal_score', 100):.0f}/100",
                "Utility Score": f"{rec['score']:.1f}/100",
                "Positioning": rec.get("positioning") or "-",
            })
        st.dataframe(table_data, use_container_width=True, hide_index=True)

        # --- Radar/bar chart: utility breakdown comparison ---
        st.subheader("Utility breakdown")
        chart_data = {}
        criteria = ["price", "performance", "reviews", "battery", "warranty"]
        for rec in recs[:5]:
            label = f"#{rec['rank']} {rec['name'][:30]}"
            chart_data[label] = [rec["breakdown"][c] for c in criteria]

        import pandas as pd

        df_chart = pd.DataFrame(chart_data, index=[c.capitalize() for c in criteria])
        st.bar_chart(df_chart)

        # --- Goal compliance overview ---
        st.subheader("Goal compliance")
        goal_data = []
        for rec in recs:
            gd = rec.get("goal_detail", {})
            goal_data.append({
                "Product": f"#{rec['rank']} {rec['name'][:45]}",
                "Budget": "✅" if gd.get("meets_budget", True) else f"❌ (-{gd.get('budget_penalty', 0):.0f})",
                "RAM": "✅" if gd.get("meets_ram", True) else f"❌ (-{gd.get('ram_penalty', 0):.0f})",
                "Storage": "✅" if gd.get("meets_storage", True) else f"❌ (-{gd.get('storage_penalty', 0):.0f})",
                "Goal Score": f"{rec.get('goal_score', 100):.0f}/100",
            })
        st.dataframe(goal_data, use_container_width=True, hide_index=True)

        # --- Detailed product cards ---
        st.subheader("Detailed results")
        for rec in recs:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"### #{rec['rank']} — {rec['name']}")
                    seller = rec.get("seller_name") or rec.get("source")
                    brand = rec.get("brand")
                    st.caption(f"{brand + ' · ' if brand else ''}Seller: {seller}")
                with col2:
                    st.metric("Total price", f"{rec['total_price']:.2f} EUR")
                with col3:
                    st.metric("Score", f"{rec['score']:.1f} / 100")

                # Goal + Utility side by side
                gcol, ucol = st.columns(2)
                with gcol:
                    goal_score = rec.get("goal_score", 100)
                    color = "🟢" if goal_score >= 80 else "🟡" if goal_score >= 50 else "🔴"
                    st.markdown(f"**Goal Score:** {color} {goal_score:.0f}/100")
                    gd = rec.get("goal_detail", {})
                    if gd.get("total_penalty", 0) > 0:
                        penalties = []
                        if not gd.get("meets_budget", True):
                            penalties.append(f"Budget: -{gd['budget_penalty']:.0f}")
                        if not gd.get("meets_ram", True):
                            penalties.append(f"RAM: -{gd['ram_penalty']:.0f}")
                        if not gd.get("meets_storage", True):
                            penalties.append(f"Storage: -{gd['storage_penalty']:.0f}")
                        st.caption("Penalties: " + ", ".join(penalties))

                with ucol:
                    if rec.get("positioning"):
                        st.info(rec["positioning"])

                st.markdown(f"**Why:** {rec['why']}")

                with st.expander("Score breakdown"):
                    bd = rec["breakdown"]
                    cols = st.columns(5)
                    labels = ["Price", "Performance", "Reviews", "Battery", "Warranty"]
                    values = [bd["price"], bd["performance"], bd["reviews"], bd["battery"], bd["warranty"]]
                    for col, label, val in zip(cols, labels, values):
                        col.metric(label, f"{val:.0f}")

                if rec.get("missing_data"):
                    st.warning(f"Missing data: {', '.join(rec['missing_data'])}")

                if rec.get("url"):
                    st.markdown(f"[View on seller's site]({rec['url']})")

    # --- Rejected products ---
    if result.get("rejected"):
        with st.expander(f"Rejected products ({len(result['rejected'])})"):
            for rej in result["rejected"]:
                seller = rej.get("seller_name") or rej.get("source", "unknown")
                st.markdown(f"**{rej['name']}** (Seller: {seller})")
                for reason in rej["reasons"]:
                    st.markdown(f"- {reason}")
