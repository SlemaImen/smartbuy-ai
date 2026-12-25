"""Saved products."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st

from ui.components import product_grid
from ui.layout import empty_state, go_to, init_session, page_title
from config.translations import t

lang = init_session()
favorites = st.session_state.store.favorites()

page_title(t("favorites", lang), t("favorites_help", lang) if favorites else "")
if favorites:
    product_grid(favorites, lang, "favorites", show_rank=False)
else:
    empty_state(t("favorites_empty", lang), t("no_favorites", lang), icon="favorite")
    if st.button(t("start_search", lang), type="primary", icon=":material/search:"):
        go_to("discover")
