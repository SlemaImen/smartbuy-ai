"""The few products worth a look, with reasons, drawbacks and what is not known."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from html import escape

import streamlit as st

from config.translations import t
from services.product_comparison import highlights
from ui.components import image_html, plain, safe_url, score_ring, toggle_favorite
from ui.explanations import best_use, reasons
from ui.layout import empty_state, go_to, init_session, page_title

LABELS = {
    "best_overall": "label_match", "best_value": "label_value",
    "best_budget": "label_budget", "best_quality": "label_quality",
}

lang = init_session()
store = st.session_state.store
result = st.session_state.current_result


def section(title: str, texts: list[str], kind: str, mark: str) -> str:
    items = "".join(
        f'<li class="why-{kind}"><b aria-hidden="true">{mark}</b><span>{escape(text)}</span></li>' for text in texts
    )
    return f'<div class="advice-block"><h4>{escape(title)}</h4><ul>{items}</ul></div>' if items else ""


def advice_html(product: dict, labels: list[str]) -> str:
    plus, minus = reasons(product, lang)
    missing = [t(c, lang) for c in product.get("unknown_criteria", [])]
    if product.get("shipping_cost") is None:
        missing.append(t("shipping", lang))
    badges = "".join(f'<span class="badge badge-best">{escape(t(label, lang))}</span>' for label in labels)
    seller = escape(str(product.get("seller_name") or t("not_provided", lang)))
    use = best_use(product, (result["request"] or {}).get("category"), lang) or t("use_unknown", lang)
    return (
        f'<div class="advice">{image_html(product.get("image_url"), product["name"], lang)}<div>'
        f'<div class="product-badges">{badges}</div><div class="product-main"><div>'
        f'<h3>{escape(product["name"])}</h3><div class="product-price">{product["total_price"]:.2f} EUR</div>'
        f'<div class="product-meta">{seller}</div></div>{score_ring(product["score"], lang)}</div>'
        f'<div class="advice-grid">{section(t("advantages", lang), plus, "plus", "+")}'
        f'{section(t("drawbacks", lang), minus, "minus", "−") or section(t("drawbacks", lang), [t("no_drawback", lang)], "unknown", "·")}'
        f'{section(t("best_for", lang), [use], "use", "→")}'
        f'{section(t("trust_missing", lang), missing, "unknown", "?")}</div></div></div>'
    )


page_title(t("reco_title", lang), t("reco_subtitle", lang))
products = (result or {}).get("recommendations", [])
if not products:
    empty_state(t("reco_empty", lang), t("reco_empty_help", lang), icon="recommend")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")
else:
    st.caption(t("reco_from", lang, query=plain(result["request"]["raw_query"][:90])))
    chosen: dict[int, list[str]] = {}
    for name, rank in highlights(products).model_dump().items():
        if rank is not None:
            chosen.setdefault(rank, []).append(LABELS[name])
    by_rank = {p["rank"]: p for p in products}
    favorites = store.favorite_ids()
    for rank in sorted(chosen):
        product = by_rank[rank]
        with st.container(border=True, key=f"advice-{rank}"):
            st.markdown(advice_html(product, chosen[rank]), unsafe_allow_html=True)
            with st.container(horizontal=True, gap="small", horizontal_alignment="right"):
                saved = product["offer_id"] in favorites
                st.button(
                    t("unwatch" if saved else "watch", lang), icon=":material/notifications:", key=f"watch_{rank}",
                    on_click=toggle_favorite, args=(product, saved),
                )
                if st.button(t("trust_check", lang), icon=":material/verified_user:", key=f"trust_{rank}"):
                    st.session_state.trust_product = product["offer_id"]
                    go_to("trust")
                if safe_url(product.get("url")):
                    st.link_button(t("view_offer", lang), product["url"], type="primary")
    st.caption(t("reco_note", lang))
