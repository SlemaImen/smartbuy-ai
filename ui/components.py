"""Product cards and detail views shared by all pages."""

from html import escape
from typing import Any
from urllib.parse import urlparse

import streamlit as st

from agents.product_research_agent import ProductResearchAgent
from tools.serpapi_google_shopping import SerpApiError
from ui.translations import t


def safe_url(url: Any) -> str | None:
    """Return the URL only if it is a plain web link; offers come from third parties."""
    try:
        return url if urlparse(url).scheme in ("http", "https") else None
    except (AttributeError, ValueError):
        return None


def plain(text: Any) -> str:
    """Neutralize Markdown in third-party text."""
    return "".join(f"\\{c}" if c in "\\`*_{}[]()#+!|<>$~:" else c for c in str(text))


def image_html(url: Any, name: str, lang: str) -> str:
    url = safe_url(url)
    content = (
        f'<img src="{escape(url)}" alt="{escape(name)}" loading="lazy" referrerpolicy="no-referrer">'
        if url else escape(t("no_image", lang))
    )
    return f'<div class="product-img">{content}</div>'


def localize_reason(reason: str, lang: str) -> str:
    label, separator, detail = reason.partition(":")
    translated = t(f"rej_{label}", lang)
    return reason if translated == f"rej_{label}" else f"{translated}{separator}{detail}"


def card_html(product: dict[str, Any], lang: str) -> str:
    badges = [f'<span class="badge badge-rank">#{int(product["rank"])}</span>']
    if product.get("positioning"):
        badges.append(f'<span class="badge">{escape(t("pos_" + product["positioning"], lang))}</span>')
    if product.get("condition"):
        badges.append(f'<span class="badge">{escape(t("cond_" + product["condition"], lang))}</span>')

    shipping = "" if product.get("shipping_cost") is not None else f' {t("shipping_unknown", lang)}'
    rating = t("reviews", lang) + " : " + t("not_provided", lang)
    if product.get("review_score") is not None:
        rating = f'★ {product["review_score"]:.1f} ({product.get("review_count") or 0})'
    seller = product.get("seller_name") or t("not_provided", lang)

    return (
        image_html(product.get("image_url"), product["name"], lang)
        + f'<div class="product-badges">{"".join(badges)}</div>'
        f'<div class="product-name" title="{escape(product["name"])}">{escape(product["name"])}</div>'
        f'<div class="product-price">{product["total_price"]:.2f} EUR</div>'
        f'<div class="product-meta">{escape(shipping)}</div>'
        f'<div class="product-meta">{escape(rating)} · {escape(t("score", lang))} {product["score"]:.0f}/100</div>'
        f'<div class="product-meta">{escape(str(seller))}</div>'
    )


def _toggle_favorite(product: dict[str, Any], is_favorite: bool) -> None:
    store = st.session_state.store
    if is_favorite:
        store.remove_favorite(product["offer_id"])
    else:
        store.add_favorite(product)


def product_card(product: dict[str, Any], lang: str, key: str, favorite_ids: set[str]) -> None:
    with st.container(border=True):
        st.markdown(card_html(product, lang), unsafe_allow_html=True)
        is_favorite = product["offer_id"] in favorite_ids
        details, favorite = st.columns([3, 1])
        if details.button(t("details", lang), key=f"{key}_details", width="stretch"):
            show_details(product, lang)
        favorite.button(
            "♥" if is_favorite else "♡",
            key=f"{key}_favorite",
            help=t("remove_favorite" if is_favorite else "add_favorite", lang),
            on_click=_toggle_favorite,
            args=(product, is_favorite),
            width="stretch",
        )
        url = safe_url(product.get("url"))
        if url:
            st.link_button(t("view_offer", lang), url, width="stretch")


def product_grid(products: list[dict[str, Any]], lang: str, key: str, per_row: int = 3) -> None:
    favorite_ids = st.session_state.store.favorite_ids()
    for start in range(0, len(products), per_row):
        columns = st.columns(per_row)
        for offset, (column, product) in enumerate(zip(columns, products[start:start + per_row])):
            with column:
                product_card(product, lang, f"{key}_{start + offset}", favorite_ids)


def show_details(product: dict[str, Any], lang: str) -> None:
    @st.dialog(t("details", lang), width="large")
    def dialog() -> None:
        details_view(product, lang)

    dialog()


def details_view(product: dict[str, Any], lang: str) -> None:
    cache = st.session_state.setdefault("details_cache", {})
    try:
        with st.spinner(t("step_details", lang)):
            details = ProductResearchAgent(cache).research(product)
    except SerpApiError:
        st.warning(t("details_unavailable", lang))
        return

    st.markdown(f"**{plain(product['name'])}**")
    images = [url for url in details["images"] if safe_url(url)] or [product.get("image_url")]
    for column, url in zip(st.columns(max(len(images[:3]), 1)), images):
        column.markdown(image_html(url, product["name"], lang), unsafe_allow_html=True)
    if details["description"]:
        st.write(plain(details["description"]))

    sellers, specs, reviews = st.tabs([t("other_sellers", lang), t("specs", lang), t("reviews", lang)])
    with sellers:
        if not details["stores"]:
            st.caption(t("not_provided", lang))
        for store in details["stores"]:
            info, link = st.columns([3, 1])
            shipping = "" if store["shipping"] is not None else f" {t('shipping_unknown', lang)}"
            info.markdown(f"**{plain(store['name'] or '?')}** · {store['total']:.2f} EUR{shipping}")
            info.caption(plain(" · ".join(store["offers"])))
            if safe_url(store["url"]):
                link.link_button(t("view_offer", lang), store["url"], width="stretch")
    with specs:
        if not details["features"]:
            st.caption(t("not_provided", lang))
        for feature in details["features"]:
            st.markdown(f"**{plain(feature['title'])}** · {plain(feature['value'])}")
    with reviews:
        if details["rating"]:
            st.markdown(f"★ **{details['rating']}** ({details['review_count'] or 0})")
        if not details["reviews"]:
            st.caption(t("not_provided", lang))
        for review in details["reviews"]:
            with st.container(border=True):
                st.markdown(f"★ {review['rating'] or '?'} · **{plain(review['title'] or '')}**")
                st.write(plain(review["text"] or ""))
                st.caption(plain(" · ".join(str(review[k]) for k in ("source", "date") if review[k])))


CRITERIA = ("price", "performance", "reviews", "battery", "warranty")


def comparison_view(products: list[dict[str, Any]], lang: str) -> None:
    for column, product in zip(st.columns(len(products)), products):
        with column, st.container(border=True):
            st.markdown(card_html(product, lang), unsafe_allow_html=True)
            for criterion in CRITERIA:
                label = t(criterion, lang)
                if criterion in product.get("unknown_criteria", []):
                    st.caption(f"{label} : {t('not_provided', lang)}")
                else:
                    value = product["breakdown"][criterion]
                    st.progress(min(value / 100, 1.0), text=f"{label} : {value:.0f}/100")
