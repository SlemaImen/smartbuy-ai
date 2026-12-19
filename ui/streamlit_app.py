"""Streamlit MVP interface for SmartBuy AI."""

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
st.title("SmartBuy AI")
st.subheader("Compare live offers from online retailers")

query = st.text_area(
    "Describe what you're looking for:",
    placeholder="Ex: Je cherche un ordinateur portable neuf pour programmer, avec au moins 16 Go de RAM, un SSD de 512 Go minimum, une bonne autonomie et un budget maximal de 1 000 €. Livraison en Belgique.",
    height=100,
)

if st.button("Search", type="primary") and query.strip():
    with st.spinner("Analyzing your request and searching products..."):
        result = run_pipeline(query)

    if result.get("search_notice"):
        st.info(result["search_notice"])

    if result.get("message") and result["message"] != result.get("search_notice"):
        st.warning(result["message"])

    if result.get("recommendations"):
        st.success(f"Found {result['total_eligible']} eligible products out of {result['total_found']} total.")
        for rec in result["recommendations"]:
            with st.container():
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"### #{rec['rank']} — {rec['name']}")
                    seller = rec.get("seller_name") or rec.get("source")
                    brand = rec.get("brand")
                    st.caption(f"{brand + ' · ' if brand else ''}Seller: {seller}")
                with col2:
                    st.metric("Total price", f"{rec['total_price']:.2f} {rec['currency']}")
                with col3:
                    st.metric("Score", f"{rec['score']:.1f} / 100")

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

                st.divider()

    if result.get("rejected"):
        with st.expander(f"Rejected products ({len(result['rejected'])})"):
            for rej in result["rejected"]:
                seller = rej.get("seller_name") or rej.get("source", "unknown")
                st.markdown(f"**{rej['name']}** (Seller: {seller})")
                for reason in rej["reasons"]:
                    st.markdown(f"- {reason}")
