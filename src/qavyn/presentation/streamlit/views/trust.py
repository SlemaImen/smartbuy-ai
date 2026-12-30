"""Trust and safety: what is known, and not known, about a seller and a product's reviews."""

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.services.trust_service import assess_trust
from qavyn.presentation.streamlit.components.insights import run_agent, trust_view
from qavyn.presentation.streamlit.components.products import image_html, plain, safe_url
from qavyn.presentation.streamlit.layout import empty_state, init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
known = [
    *(st.session_state.current_result or {}).get("recommendations", []),
    *st.session_state.compare.values(), *st.session_state.store.favorites(),
]
products = {p["offer_id"]: p for p in reversed(known)}
order = list(dict.fromkeys(p["offer_id"] for p in known))
pages = st.session_state.setdefault("details_cache", {})

page_title(t("trust_title", lang), t("trust_subtitle", lang))

if not products:
    empty_state(t("trust_empty", lang), t("trust_empty_help", lang), icon="verified_user")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")
else:
    wanted = st.session_state.pop("trust_product", None)
    if wanted in products:
        st.session_state.trust_pick = wanted
    picked = st.selectbox(
        t("trust_pick", lang), order, key="trust_pick",
        format_func=lambda i: f"{products[i]['name'][:60]} · {products[i].get('seller_name') or '?'}",
    )
    product = products[picked]
    left, right = st.columns([1, 2], gap="large")
    with left, st.container(border=True, key="panel-trust-product"):
        st.markdown(image_html(product.get("image_url"), product["name"], lang), unsafe_allow_html=True)
        st.markdown(f"**{plain(product['name'])}**")
        st.caption(f"{product['total_price']:.2f} EUR · {plain(product.get('seller_name') or t('not_provided', lang))}")
        if safe_url(product.get("url")):
            st.link_button(t("view_offer", lang), product["url"], width="stretch")
    with right:
        if picked not in pages:
            slot = st.empty()
            with slot.container(border=True, key="panel-trust-start"):
                st.markdown(f"**{t('trust_not_checked', lang)}**")
                st.caption(t("trust_cost", lang))
                check = st.button(t("trust_check", lang), type="primary", icon=":material/verified_user:", key="trust_check")
            if check:
                response = run_agent(product, "trust_agent", lang)
                if response.trust:
                    st.session_state.setdefault("trust", {})[picked] = response.trust
                    st.rerun()
        else:
            # Already paid for, by this agent or by the details of the product.
            trust = st.session_state.setdefault("trust", {}).get(picked) or assess_trust(product, pages[picked])
            st.session_state.trust[picked] = trust
            trust_view(trust, lang)
