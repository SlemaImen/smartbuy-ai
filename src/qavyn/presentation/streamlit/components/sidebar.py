"""Foot of the sidebar: who is signed in, and the way out."""

from html import escape

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.entities.user import User
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.mascot import FACE


def avatar_html(user: User) -> str:
    return f'<span class="avatar" aria-hidden="true">{escape(user.initials)}</span>'


def account_panel(user: User | None, lang: str) -> None:
    with st.sidebar, st.container(key="account"):
        face, name, detail = (avatar_html(user), user.name, user.email) if user else (FACE, t("guest", lang), t("demo_title", lang))
        st.markdown(
            f'<div class="account-card">{face}<div><strong>{escape(name)}</strong><span>{escape(detail)}</span></div></div>',
            unsafe_allow_html=True,
        )
        if user:
            st.button(t("logout", lang), icon=":material/logout:", key="logout", on_click=session.sign_out, width="stretch")
