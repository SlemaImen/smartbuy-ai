"""Product cards, comparison table and detail view shared by all pages."""

from html import escape
from typing import Any
from urllib.parse import urlparse

import streamlit as st

from qavyn.application.use_cases.research_product import ProductResearchAgent
from qavyn.config.stores import sold_by
from qavyn.config.translations import t
from qavyn.domain.services.price_service import offer_price
from qavyn.domain.services.promotion_service import discount
from qavyn.domain.services.trust_service import find_store, seller_facts
from qavyn.infrastructure.external.serpapi.google_shopping import SerpApiError
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit.components.explanations import CRITERIA, explain

MAX_COMPARED = 4
REASON_MARKS = {"plus": "+", "minus": "−", "unknown": "?"}
REASON_TITLES = {"plus": "advantages", "minus": "drawbacks"}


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


def rejected_list(result: dict[str, Any], lang: str) -> None:
    for product in result["rejected"]:
        reasons = "; ".join(localize_reason(reason, lang) for reason in product["reasons"])
        st.markdown(f"**{plain(product['name'][:70])}** · {plain(reasons)}")


def size_label(gigabytes: int, lang: str) -> str:
    if gigabytes >= 1024 and gigabytes % 1024 == 0:
        return f"{gigabytes // 1024} {t('unit_tb', lang)}"
    return f"{gigabytes} {t('unit_gb', lang)}"


def score_ring(score: float, lang: str) -> str:
    value = max(0, min(100, round(score)))
    label = t("ai_score", lang)
    return (
        f'<div class="score" title="{escape(t("ai_score_help", lang))}">'
        f'<div class="score-ring" role="img" aria-label="{escape(label)} {value}/100" '
        f'style="background: conic-gradient(var(--ai) {value}%, var(--track) {value}%)">'
        f'<span>{value}</span></div><div class="score-label">{escape(label)}</div></div>'
    )


def why_html(product: dict[str, Any], lang: str) -> str:
    reasons, explained = "", explain(product, lang)
    for kind, mark in REASON_MARKS.items():
        items = "".join(
            f'<li class="why-{kind}"><b aria-hidden="true">{mark}</b><span>{escape(reason.text)}</span></li>'
            for reason in explained if reason.kind == kind
        )
        title = f'<div class="why-kind">{escape(t(REASON_TITLES[kind], lang))}</div>' if kind in REASON_TITLES else ""
        reasons += f'<div class="why-block block-{kind}">{title}<ul>{items}</ul></div>' if items else ""
    bars = ""
    smart = product.get("smart")
    if smart:
        scores = {c: (f'{t(f"sv_{c}", lang)} ({smart["weights"][c]:.0%})', smart["scores"][c]) for c in smart["weights"]}
    else:
        unknown = product.get("unknown_criteria", [])
        scores = {c: (t(c, lang), None if c in unknown else product["breakdown"][c]) for c in CRITERIA}
    for label, value in scores.values():
        label = escape(label)
        if value is None:
            bars += f'<div class="bar-row"><span>{label}</span><em>{escape(t("not_provided", lang))}</em></div>'
        else:
            value = round(value)
            bars += (
                f'<div class="bar-row"><span>{label}</span><i class="bar"><i style="width: {value}%"></i></i>'
                f"<b>{value}</b></div>"
            )
    return (
        f'<div class="why"><div class="why-title">{escape(t("why_title", lang))}</div>{reasons}'
        f'<details><summary>{escape(t("score_detail", lang))} · '
        f'{escape(t("coverage", lang, known=sum(v is not None for _, v in scores.values()), total=len(scores)))}</summary>'
        f"{bars}</details></div>"
    )


def is_preferred(product: dict[str, Any], preferences: dict[str, Any]) -> bool:
    brand = (product.get("brand") or "").lower()
    return brand in [b.lower() for b in preferences.get("brands") or []] \
        or sold_by(product.get("seller_name"), preferences.get("stores") or [])


def shipping_label(product: dict[str, Any], lang: str) -> str | None:
    cost = product.get("shipping_cost")
    return None if cost is None else f"{cost:.2f} EUR" if cost else t("free", lang)


def _offer_facts(product: dict[str, Any], page: dict[str, Any] | None, lang: str) -> str:
    """Brand, merchant, delivery and stock. What the source does not give is said, not hidden."""
    facts = seller_facts(product, page) if page else {}
    rows = [
        ("brand", product.get("brand")), ("seller", product.get("seller_name")),
        ("shipping", shipping_label(product, lang) or facts.get("delivery")),
        ("fact_availability", facts.get("availability")),
    ]
    return '<dl class="facts">' + "".join(
        f"<div><dt>{escape(t(label, lang))}</dt>"
        + (f"<dd>{escape(str(value))}</dd></div>" if value else f'<dd class="missing">{escape(t("not_provided", lang))}</dd></div>')
        for label, value in rows
    ) + "</dl>"


def deal_badge(product: dict[str, Any], lang: str) -> str:
    percent = discount(product)
    return f'<span class="badge badge-good">{escape(t("promo_badge", lang, percent=percent))}</span>' if percent else ""


def old_price_html(product: dict[str, Any], lang: str, history: list[dict[str, Any]] | None = None) -> str:
    """The seller's earlier price, named as such, beside the prices QAVYN recorded itself."""
    if not discount(product):
        return ""
    recorded = ""
    if len(history or []) >= 2:
        prices = [point["price"] for point in history]
        text = t("promo_recorded", lang, n=len(prices), low=f"{min(prices):.2f}", high=f"{max(prices):.2f}")
        recorded = f'<div class="product-meta seen">{escape(text)}</div>'
    return (
        f'<div class="product-meta old-price">{escape(t("promo_old_price", lang))} <s>{product["old_price"]:.2f} EUR</s></div>{recorded}'
    )


def price_records(product: dict[str, Any]) -> list[dict[str, Any]]:
    """Recorded prices, read only where a promotion can be compared with them."""
    return st.session_state.store.price_history(product["offer_id"], product.get("seller_name")) if discount(product) else []


def card_html(
    product: dict[str, Any], lang: str, show_rank: bool = True,
    page: dict[str, Any] | None = None, preferred: bool = False, history: list[dict[str, Any]] | None = None,
) -> str:
    is_best = show_rank and product["rank"] == 1
    badges = []
    if is_best:
        badges.append(f'<span class="badge badge-best">{escape(t("best_match", lang))}</span>')
    elif show_rank:
        badges.append(f'<span class="badge badge-rank">#{int(product["rank"])}</span>')
    badges.append(deal_badge(product, lang))
    if product.get("positioning") and product["rank"] != 1:
        badges.append(f'<span class="badge badge-ai">{escape(t("pos_" + product["positioning"], lang))}</span>')
    if preferred:
        badges.append(f'<span class="badge badge-ai">{escape(t("preferred", lang))}</span>')
    if product.get("condition"):
        badges.append(f'<span class="badge">{escape(t("cond_" + product["condition"], lang))}</span>')

    shipping = t("included" if product.get("shipping_cost") is not None else "shipping_unknown", lang)
    if product.get("review_score") is not None:
        rating = (
            f'<span class="stars">★ {product["review_score"]:.1f}</span> '
            f'({product.get("review_count") or 0})'
        )
    else:
        rating = escape(f'{t("reviews", lang)} : {t("not_provided", lang)}')
    specs = product.get("specs") or {}
    facts = []
    if specs.get("ram_gb"):
        facts.append(f'{size_label(specs["ram_gb"], lang)} {t("ram", lang)}')
    if specs.get("storage_gb"):
        facts.append(size_label(specs["storage_gb"], lang))
    name = escape(product["name"])
    if product.get("shipping_cost"):
        shipping = f'{offer_price(product):.2f} + {product["shipping_cost"]:.2f} ({t("shipping", lang).lower()})'
    seen = ""
    if product.get("collected_at") and not product.get("added_at"):
        date = str(product["collected_at"])[:16].replace("T", " ")
        seen = f'<div class="product-meta seen">{escape(t("seen_on", lang, date=date))}</div>'

    saved = ""
    if product.get("added_at"):
        saved = f'<div class="product-meta">{escape(t("favorite_price_note", lang, date=product["added_at"]))}</div>'

    return (
        f'<div class="product">{image_html(product.get("image_url"), product["name"], lang)}'
        f'<div class="product-body"><div class="product-badges">{"".join(badges)}</div>'
        f'<div class="product-name" title="{name}">{name}</div>'
        f'<div class="product-main"><div><div class="product-price">{product["total_price"]:.2f} EUR</div>'
        f'{old_price_html(product, lang, history)}<div class="product-meta">{escape(shipping)}</div>'
        f'<div class="product-meta">{rating}</div></div>{score_ring(product["score"], lang)}</div>'
        f'<div class="product-meta">{" · ".join(facts)}</div>{_offer_facts(product, page, lang)}{saved}{seen}'
        f"{why_html(product, lang)}</div></div>"
    )


def toggle_favorite(product: dict[str, Any], is_favorite: bool) -> None:
    store = st.session_state.store
    if is_favorite:
        store.remove_favorite(product["offer_id"])
    else:
        store.add_favorite(product)


def _toggle_compare(product: dict[str, Any]) -> None:
    compared = st.session_state.compare
    if compared.pop(product["offer_id"], None) is None:
        compared[product["offer_id"]] = product


def _add_to_cart(product: dict[str, Any], lang: str) -> None:
    PurchaseStore(st.session_state.store.path).add(product)
    st.session_state.pop(f"qty_{product['offer_id']}", None)
    st.toast(t("added_to_cart", lang), icon=":material/shopping_cart:")


def product_card(
    product: dict[str, Any], lang: str, key: str, favorite_ids: set[str],
    featured: bool = False, show_rank: bool = True,
) -> None:
    style = "featured" if featured else "best" if show_rank and product["rank"] == 1 else "card"
    with st.container(border=True, key=f"product-{style}-{key}"):
        page = st.session_state.get("details_cache", {}).get(product["offer_id"])
        preferred = is_preferred(product, st.session_state.store.preferences())
        st.markdown(card_html(product, lang, show_rank, page, preferred, price_records(product)), unsafe_allow_html=True)
        with st.container(key=f"actions-{key}", gap="small"):
            url = safe_url(product.get("url"))
            if url:
                st.link_button(t("view_product", lang), url, type="primary", width="stretch")
            with st.container(horizontal=True, wrap=False, gap="small"):
                if st.button(t("details", lang), key=f"{key}_details", type="secondary" if url else "primary", width="stretch"):
                    show_details(product, lang)
                compared = st.session_state.compare
                selected = product["offer_id"] in compared
                full = len(compared) >= MAX_COMPARED and not selected
                st.button(
                    t("compare_added" if selected else "compare_add", lang),
                    icon=":material/check:" if selected else None,
                    key=f"{key}_compare", disabled=full,
                    help=t("compare_full", lang) if full else None,
                    on_click=_toggle_compare, args=(product,), width="stretch",
                )
                st.button(
                    "", icon=":material/add_shopping_cart:", key=f"{key}_cart", help=t("add_to_cart", lang),
                    on_click=_add_to_cart, args=(product, lang),
                )
                is_favorite = product["offer_id"] in favorite_ids
                st.button(
                    "♥" if is_favorite else "♡",
                    key=f"{key}_favorite",
                    help=t("remove_favorite" if is_favorite else "add_favorite", lang),
                    on_click=toggle_favorite, args=(product, is_favorite),
                )


def product_grid(products: list[dict[str, Any]], lang: str, key: str, show_rank: bool = True) -> None:
    """Cards in 3, 2 or 1 columns; the column count is set in styles.css."""
    favorite_ids = st.session_state.store.favorite_ids()
    with st.container(key=f"grid-{key}"):
        for i, product in enumerate(products):
            product_card(product, lang, f"{key}_{i}", favorite_ids, show_rank=show_rank)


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
        st.warning(t("details_unavailable", lang), icon=":material/info:")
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
            info.caption(plain(" · ".join(filter(None, [store.get("discount"), *store["offers"]]))))
            if store.get("coupon"):
                info.caption(f":material/sell: {t('promo_coupon', lang)} **{plain(store['coupon'])}**")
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


def _comparison_rows(
    products: list[dict[str, Any]], lang: str, same_search: bool, pages: dict[str, dict[str, Any]],
) -> list[tuple[str, list[Any], list[str | None], Any]]:
    """Rows as (label, raw values, displayed values, function picking the best value)."""

    def row(label: str, values: list[Any], show, best=None):
        return label, values, [None if v is None else show(v) for v in values], best

    def spec(name: str) -> list[Any]:
        return [(p.get("specs") or {}).get(name) for p in products]

    def field(name: str) -> list[Any]:
        return [p.get(name) for p in products]

    facts = [seller_facts(p, pages[p["offer_id"]]) if p["offer_id"] in pages else {} for p in products]
    stores = [find_store(p, pages[p["offer_id"]]) if p["offer_id"] in pages else None for p in products]
    # Sellers of the product page are sorted by price.
    elsewhere = [
        next((s for s in pages.get(p["offer_id"], {}).get("stores", []) if s is not own), None) for p, own in zip(products, stores)
    ]
    performance = [
        p["breakdown"]["performance"] if same_search and "performance" not in p["unknown_criteria"] else None
        for p in products
    ]
    return [
        row(t("total_price", lang), field("total_price"), lambda v: f"{v:.2f} EUR", min),
        row(t("promo_old_price", lang), [p["old_price"] if discount(p) else None for p in products], lambda v: f"{v:.2f} EUR"),
        row(t("shipping", lang), [shipping_label(p, lang) or f.get("delivery") for p, f in zip(products, facts)], str),
        row(t("rating", lang), field("review_score"), lambda v: f"★ {v:.1f}", max),
        row(t("review_count", lang), field("review_count"), str),
        row(t("condition", lang), field("condition"), lambda v: t(f"cond_{v}", lang)),
        row(t("ram", lang), spec("ram_gb"), lambda v: size_label(v, lang), max),
        row(t("storage", lang), spec("storage_gb"), lambda v: size_label(v, lang), max),
        row(t("processor", lang), spec("cpu"), str),
        row(t("battery", lang), spec("battery_hours"), lambda v: f"{v:g} h", max),
        row(t("performance", lang), performance, lambda v: f"{v:.0f}/100"),
        row(t("seller", lang), field("seller_name"), str),
        row(t("best_elsewhere", lang), elsewhere, lambda s: f"{s['total']:.2f} EUR · {s['name']}"),
        row(t("fact_seller_rating", lang), [(s or {}).get("rating") for s in stores], lambda v: f"★ {v:.1f}", max),
        *(row(t(f"fact_{name}", lang), [f.get(name) for f in facts], str) for name in ("availability", "warranty", "returns")),
    ]


def comparison_html(
    products: list[dict[str, Any]], lang: str, same_search: bool = True, pages: dict[str, dict[str, Any]] | None = None,
) -> str:
    heads = "".join(
        f'<th scope="col">{image_html(p.get("image_url"), p["name"], lang)}'
        f'<div class="product-name" title="{escape(p["name"])}">{escape(p["name"])}</div></th>'
        for p in products
    )
    top = max(p["score"] for p in products)
    scores = "".join(
        f'<td class="{"best" if same_search and p["score"] == top else ""}">{score_ring(p["score"], lang)}</td>'
        for p in products
    )
    body, missing = f'<tr><th scope="row">{escape(t("ai_score", lang))}</th>{scores}</tr>', []
    for label, values, shown, pick in _comparison_rows(products, lang, same_search, pages or {}):
        known = [v for v in values if v is not None]
        if not known:
            missing.append(label)
            continue
        best = pick(known) if pick and len({str(v) for v in known}) > 1 else None
        cells = ""
        for value, text in zip(values, shown):
            if text is None:
                cells += f'<td class="missing">{escape(t("not_provided", lang))}</td>'
            elif best is not None and value == best:
                cells += f'<td class="best">{escape(text)}<small>{escape(t("best_value", lang))}</small></td>'
            else:
                cells += f"<td>{escape(text)}</td>"
        body += f'<tr><th scope="row">{escape(label)}</th>{cells}</tr>'

    links = ""
    for p in products:
        url = safe_url(p.get("url"))
        link = ""
        if url:
            label = escape(t("view_product", lang))
            link = f'<a class="table-action" href="{escape(url)}" target="_blank" rel="noopener noreferrer">{label}</a>'
        links += f"<td>{link}</td>"
    note = ""
    if missing:
        note = f'<p class="table-note">{escape(t("why_unknown", lang, criteria=", ".join(missing)))}</p>'
    return (
        '<div class="compare-scroll" tabindex="0"><table class="compare"><thead><tr><td></td>'
        f"{heads}</tr></thead><tbody>{body}<tr><td></td>{links}</tr></tbody></table></div>{note}"
    )


def comparison_view(products: list[dict[str, Any]], lang: str, same_search: bool = True) -> None:
    if not same_search:
        st.caption(t("compare_scores_note", lang))
    pages = st.session_state.get("details_cache", {})
    st.markdown(comparison_html(products, lang, same_search, pages), unsafe_allow_html=True)
