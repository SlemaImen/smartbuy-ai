"""QAVYN entry point: who is there, the page frame, then the page itself."""

import sys
from pathlib import Path

# Lets `streamlit run` find the qavyn package when it is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import streamlit as st

from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.brand import BRAND
from qavyn.presentation.streamlit.components.sidebar import account_panel
from qavyn.presentation.streamlit.layout import ASSETS, apply_styles, demo_notice, footer, language_selector
from qavyn.presentation.streamlit.navigation import is_open, navigation, redirect

st.set_page_config(page_title=BRAND, page_icon=str(ASSETS / "mark.svg"), layout="wide")
lang, user = session.start()
apply_styles(lang)
page = navigation(lang, user)
redirect(page, user)
session.update_cookie()
language_selector(lang)
if is_open(user):
    account_panel(user, lang)
demo_notice(lang)
page.run()
# The message field stays at the bottom of the conversation, where a footer would get in the way.
if page.url_path != st.session_state.pages["assistant"].url_path:
    footer(lang)
