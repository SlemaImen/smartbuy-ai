"""Login."""

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.config.translations import t
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.auth_forms import announce, auth_frame, email_field, password_field, show_error
from qavyn.presentation.streamlit.navigation import go_to

lang = st.session_state.lang

with auth_frame(t("login_title", lang), t("login_text", lang), lang):
    announce(lang)
    with st.form("login", border=False):
        email = email_field(lang, "login_email", st.session_state.get("known_email", ""))
        password = password_field(t("password", lang), "login_password")
        # Without the cookie there is nothing to remember: the choice is only offered when it works.
        remember = session.cookies_available() and st.checkbox(t("remember_me", lang), key="login_remember")
        submitted = st.form_submit_button(t("sign_in", lang), type="primary", width="stretch")
    if submitted:
        try:
            session.sign_in(email, password, remember)
        except AuthError as error:
            if error.code == "unverified":
                st.session_state.known_email = email
                try:
                    AuthService().send_verification(email, lang)
                except AuthError:
                    pass  # one was sent a moment ago; the next page can send another
                go_to("verify")
            show_error(error.code, lang)
        else:
            st.session_state.pop("known_email", None)
            st.rerun()
    with st.container(horizontal=True, horizontal_alignment="distribute", key="auth-links"):
        if st.button(t("forgot_password", lang), type="tertiary", key="to_recover"):
            st.session_state.known_email = email
            go_to("recover")
        if st.button(t("no_account", lang), type="tertiary", key="to_register"):
            go_to("register")
