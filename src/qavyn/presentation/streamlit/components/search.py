"""Search form, filters and sorting. Turns UI choices into inputs for the existing pipeline."""

import math
from typing import Any, Callable

import streamlit as st

from qavyn.application.services.request_analyzer import CATEGORIES
from qavyn.application.services.shopping_service import ConversationState, Reply, ShoppingAssistant
from qavyn.application.workflows.shopping_workflow import run_pipeline, understand_request
from qavyn.config.brands import BRANDS
from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.config.translations import t
from qavyn.domain.services.trust_service import is_in_stock
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest
from qavyn.presentation.streamlit.components.products import size_label

LIMIT_FILTERS = {
    "max_budget": "filter_budget", "condition": "condition", "min_ram_gb": "filter_ram",
    "min_storage_gb": "filter_storage", "delivery_country": "delivery_country",
}
SORTS = ("recommended", "price_low", "price_high", "rating")


def sort_products(products: list[dict[str, Any]], order: str) -> list[dict[str, Any]]:
    """Reorder for display only; each product keeps the rank computed by the agents."""
    keys = {
        "recommended": lambda p: p["rank"],
        "price_low": lambda p: p["total_price"],
        "price_high": lambda p: -p["total_price"],
        "rating": lambda p: (-(p.get("review_score") or 0), -(p.get("review_count") or 0)),
    }
    return sorted(products, key=keys[order])


def apply_filters(request: CustomerRequest, filters: dict[str, Any]) -> CustomerRequest:
    """A filter the user set wins over what was understood from the text."""
    limits = {name: filters[name] for name in LIMIT_FILTERS if filters.get(name)}
    updates: dict[str, Any] = {
        "hard_constraints": request.hard_constraints.model_copy(update=limits),
    }
    brands = filters.get("brands")
    if brands:
        terms = request.search_terms or request.raw_query
        extra = [b for b in brands if b.lower() not in terms.lower()]
        updates["brands"] = brands
        updates["excluded_brands"] = [b for b in request.excluded_brands if b not in brands]
        updates["search_terms"] = " ".join([terms, *extra]) if len(brands) == 1 else terms
    category = filters.get("category")
    if category and category != request.category:
        updates["category"] = category
        updates["search_terms"] = f"{category} {updates.get('search_terms') or request.search_terms or request.raw_query}"
    return request.model_copy(update=updates)


def run_search(query: str, filters: dict[str, Any], on_step: Callable[[str], None]) -> dict[str, Any]:
    store = st.session_state.store
    preferences = store.preferences()
    request = apply_filters(understand_request(query, preferences, on_step), filters)
    result = run_pipeline(query, request=request, preferences=preferences, on_step=on_step)
    if result["recommendations"]:
        store.add_search(query, result)
    return result


def load_past_search(result: dict[str, Any], lang: str) -> None:
    st.session_state.current_result = result
    continue_in_chat(result, lang)


def continue_in_chat(result: dict[str, Any], lang: str) -> None:
    """Hand the results to the assistant, keeping the conversation they may come from."""
    state = st.session_state.get("chat_state")
    if state is not None and state.result is result:
        return
    if state is not None:
        ShoppingAssistant(st.session_state.store).drop(state)
    state = ConversationState()
    state.load_result(result)
    st.session_state.chat_state = state
    st.session_state.chat_log = [
        {"role": "user", "text": result["request"]["raw_query"]},
        {"role": "assistant", "reply": Reply(
            text=t("chat_continue", lang, n=len(result["recommendations"])), products=result["recommendations"], result=result,
        )},
    ]


def refine_results(products: list[dict[str, Any]], lang: str) -> list[dict[str, Any]]:
    """Filters on the offers already found: free, instant, and never changing their ranks."""
    pages = st.session_state.get("details_cache", {})
    prices = [p["total_price"] for p in products]
    low, high = math.floor(min(prices)), math.ceil(max(prices))
    brands = sorted({p["brand"] for p in products if p.get("brand")}, key=str.lower)
    sellers = sorted({p["seller_name"] for p in products if p.get("seller_name")}, key=str.lower)
    in_stock = {p["offer_id"] for p in products if is_in_stock(p, pages.get(p["offer_id"]))}
    shipped = {p["offer_id"] for p in products if p.get("shipping_cost") is not None}
    with st.expander(t("refine_results", lang), icon=":material/filter_list:"):
        columns = st.columns(3)
        limits = columns[0].slider(f"{t('total_price', lang)} (EUR)", low, high, (low, high), key="rf_price") \
            if high > low else (low, high)
        brand = columns[1].multiselect(t("brand", lang), brands, key="rf_brand", placeholder=t("filter_any", lang))
        seller = columns[2].multiselect(t("seller", lang), sellers, key="rf_seller", placeholder=t("filter_any", lang))
        with st.container(horizontal=True):
            # Google Shopping rarely tells: the box is only offered when it can match something.
            only_shipped = st.checkbox(t("only_shipping", lang), key="rf_shipping", disabled=not shipped)
            only_stock = st.checkbox(t("only_stock", lang), key="rf_stock", disabled=not in_stock)
        if not shipped or not in_stock:
            st.caption(t("filter_unknown", lang))
    return [
        p for p in products
        if limits[0] <= p["total_price"] <= limits[1]
        and (not brand or p.get("brand") in brand) and (not seller or p.get("seller_name") in seller)
        and (not only_shipped or p["offer_id"] in shipped) and (not only_stock or p["offer_id"] in in_stock)
    ]


def forget_refinements() -> None:
    for key in [k for k in st.session_state if str(k).startswith("rf_")]:
        del st.session_state[key]


def _any(lang: str, show: Callable[[Any], str]) -> Callable[[Any], str]:
    return lambda value: t("filter_any", lang) if value is None else show(value)


def _set_query(text: str) -> None:
    st.session_state.search_query = text
    st.session_state.search_requested = True


def example_chips(examples: list[str]) -> None:
    with st.container(horizontal=True, key="examples", gap="small"):
        for i, example in enumerate(examples):
            st.button(example, key=f"example_{i}", on_click=_set_query, args=(example,))


def search_form(lang: str) -> tuple[str, dict[str, Any], bool]:
    """Render the search field and filters. Returns the query, the filters and whether to search."""
    saved = st.session_state.setdefault("search_filters", {})
    # Streamlit drops widget values when another page is shown, so they are restored here.
    st.session_state.setdefault("search_query", st.session_state.get("last_query", ""))
    for name in (*LIMIT_FILTERS, "brands", "category"):
        st.session_state.setdefault(f"filter_{name}", saved.get(name, [] if name == "brands" else None))

    country = st.session_state.store.preferences().get("country", "BE")
    with st.container(key="search-panel"):
        with st.form("search", border=False, enter_to_submit=True):
            with st.container(key="search-row"):
                field, button = st.columns([5, 1], vertical_alignment="bottom")
                query = field.text_input(
                    t("search_label", lang), key="search_query",
                    placeholder=t("search_short_placeholder", lang), icon=":material/search:",
                    label_visibility="collapsed",
                )
                submitted = button.form_submit_button(t("search_button", lang), type="primary", width="stretch")
            active = sum(bool(value) for value in saved.values())
            # Only shown on small screens, where it folds the filters (see styles.css).
            with st.container(key="filter-toggle"):
                st.checkbox(t("filters", lang) + (f" ({active})" if active else ""), key="filters_open")
            with st.container(key="filters"):
                values: dict[str, Any] = {}
                columns = st.columns(3)
                values["max_budget"] = columns[0].number_input(
                    t("filter_budget", lang), min_value=1.0, step=50.0, format="%.0f",
                    key="filter_max_budget", placeholder=t("filter_any", lang),
                )
                values["condition"] = columns[1].selectbox(
                    t("condition", lang), [None, "new", "refurbished", "used"], key="filter_condition",
                    placeholder=t("filter_any", lang),
                    format_func=_any(lang, lambda v: t(f"cond_{v}", lang)),
                )
                values["brands"] = columns[2].multiselect(
                    t("brand", lang), sorted(BRANDS, key=str.lower), key="filter_brands",
                    placeholder=t("filter_any", lang),
                )
                columns = st.columns(4)
                values["category"] = columns[3].selectbox(
                    t("category", lang), [None, *CATEGORIES], key="filter_category", placeholder=t("filter_any", lang),
                    format_func=_any(lang, lambda v: t(f"cat_{v}", lang)),
                )
                values["min_ram_gb"] = columns[0].selectbox(
                    t("filter_ram", lang), [None, 4, 8, 12, 16, 32, 64], key="filter_min_ram_gb",
                    placeholder=t("filter_any", lang),
                    format_func=_any(lang, lambda v: size_label(v, lang)),
                )
                values["min_storage_gb"] = columns[1].selectbox(
                    t("filter_storage", lang), [None, 64, 128, 256, 512, 1024], key="filter_min_storage_gb",
                    placeholder=t("filter_any", lang),
                    format_func=_any(lang, lambda v: size_label(v, lang)),
                )
                values["delivery_country"] = columns[2].selectbox(
                    t("delivery_country", lang), [None, *SUPPORTED_COUNTRIES], key="filter_delivery_country",
                    placeholder=t("filter_country_default", lang, country=country),
                    format_func=lambda v: v or t("filter_country_default", lang, country=country),
                )
    requested = st.session_state.pop("search_requested", False)
    if submitted or requested:
        st.session_state.search_filters = values
        st.session_state.last_query = query
    return query.strip(), values, submitted or requested


def understood_criteria(result: dict[str, Any], lang: str) -> list[str]:
    """Short labels for the criteria that shaped a result."""
    return request_labels(CustomerRequest(**result["request"]), lang)


def request_labels(request: CustomerRequest, lang: str) -> list[str]:
    limits = request.hard_constraints
    labels = []
    if limits.max_budget:
        labels.append(f"≤ {limits.max_budget:g} EUR")
    if limits.condition:
        labels.append(t(f"cond_{limits.condition}", lang))
    if limits.min_ram_gb:
        labels.append(f"{t('ram', lang)} ≥ {size_label(limits.min_ram_gb, lang)}")
    if limits.min_storage_gb:
        labels.append(f"{t('storage', lang)} ≥ {size_label(limits.min_storage_gb, lang)}")
    if limits.delivery_country:
        labels.append(limits.delivery_country)
    excluded = [f"{t('without', lang)} {brand}" for brand in request.excluded_brands]
    return [*labels, *request.brands, *excluded, *request.stores]
