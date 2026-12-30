"""Cards of the offers on promotion. They were not analyzed by the agents, so they show no score or rank."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.products import deal_badge, image_html, old_price_html, price_records, safe_url
from qavyn.presentation.streamlit.navigation import go_to


def deal_html(product: dict[str, Any], lang: str, history: list[dict[str, Any]] | None = None) -> str:
    new = f'<span class="badge badge-best">{escape(t("promo_is_new", lang))}</span>' if product.get("is_new") else ""
    # New is the usual condition: saying it beside "new deal" would confuse.
    used = product.get("condition") not in (None, "new")
    condition = f'<span class="badge">{escape(t("cond_" + product["condition"], lang))}</span>' if used else ""
    rating = f'<span class="stars">★ {product["review_score"]:.1f}</span> ({product.get("review_count") or 0}) · ' \
        if product.get("review_score") is not None else ""
    shipping = t("included" if product.get("shipping_cost") is not None else "shipping_unknown", lang)
    name = escape(product["name"])
    return (
        f'<div class="product">{image_html(product.get("image_url"), product["name"], lang)}'
        f'<div class="product-badges">{deal_badge(product, lang)}{new}{condition}</div>'
        f'<div class="product-name" dir="auto" title="{name}">{name}</div>'
        f'<div class="product-price">{product["total_price"]:.2f} EUR</div>{old_price_html(product, lang, history)}'
        f'<div class="product-meta">{escape(shipping)}</div>'
        f'<div class="product-meta">{rating}{escape(product.get("seller_name") or t("not_provided", lang))}</div></div>'
    )


def _ask(product: dict[str, Any]) -> None:
    st.session_state.pending_prompt = product["name"]


def deal_grid(products: list[dict[str, Any]], lang: str, key: str) -> None:
    with st.container(key=f"grid-{key}"):
        for i, product in enumerate(products):
            with st.container(border=True, key=f"product-deal-{key}_{i}"):
                st.markdown(deal_html(product, lang, price_records(product)), unsafe_allow_html=True)
                with st.container(key=f"actions-{key}_{i}", gap="small"):
                    if url := safe_url(product.get("url")):
                        st.link_button(t("view_product", lang), url, type="primary", width="stretch")
                    if st.button(
                        t("promo_ask", lang), icon=":material/smart_toy:", key=f"{key}_{i}_ask", help=t("trust_cost", lang),
                        on_click=_ask, args=(product,), width="stretch",
                    ):
                        go_to("assistant")
