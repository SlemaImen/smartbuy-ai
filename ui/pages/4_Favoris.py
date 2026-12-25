"""Saved products."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st

from ui.components import product_card
from ui.translations import SHARED_CSS, apply_rtl, init_session, lang_selector, t

st.set_page_config(page_title="Favoris — SmartBuy", page_icon="❤️", layout="wide")
lang = init_session()
st.markdown(SHARED_CSS, unsafe_allow_html=True)
apply_rtl(lang)

with st.sidebar:
    lang = lang_selector("lang_fav")

st.markdown(f"## ❤️ {t('favorites', lang)}")
favorites = st.session_state.store.favorites()
if not favorites:
    st.info(t("no_favorites", lang))
    st.stop()

ids = {p["offer_id"] for p in favorites}
for start in range(0, len(favorites), 3):
    for column, product in zip(st.columns(3), favorites[start:start + 3]):
        with column:
            product_card(product, lang, f"fav_{product['offer_id']}", ids)
            st.caption(t("favorite_price_note", lang, date=product["added_at"]))
