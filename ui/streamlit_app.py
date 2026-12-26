"""Shopilot entry point: sets up the page frame and routes to the pages."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st

from ui.layout import apply_styles, demo_notice, footer, init_session, language_selector, navigation

st.set_page_config(page_title="Shopilot", page_icon=":material/shopping_bag:", layout="wide")
lang = init_session()
apply_styles(lang)
page = navigation(lang)
language_selector(lang)
demo_notice(lang)
page.run()
# The message field stays at the bottom of the conversation, where a footer would get in the way.
if page.title != st.session_state.pages["assistant"].title:
    footer(lang)
