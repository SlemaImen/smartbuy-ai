"""Confirmation of an email address with the code sent to it."""

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.auth_forms import announce, auth_frame, email_field, show_error
from qavyn.presentation.streamlit.navigation import go_to

lang = st.session_state.lang
auth = AuthService()

with auth_frame(t("verify_title", lang), t("verify_text", lang), lang):
    announce(lang)
    with st.form("verify", border=False):
        email = email_field(lang, "verify_email", st.session_state.get("known_email", ""))
        code = st.text_input(t("code", lang), key="verify_code", max_chars=12, autocomplete="one-time-code", icon=":material/pin:")
        submitted = st.form_submit_button(t("verify_button", lang), type="primary", width="stretch")
    if submitted:
        try:
            auth.verify_email(email, code)
        except AuthError as error:
            show_error(error.code, lang)
        else:
            st.session_state.update(known_email=email, auth_notice="verified")
            go_to("login")
    with st.container(horizontal=True, horizontal_alignment="distribute", key="auth-links"):
        if st.button(t("send_again", lang), type="tertiary", key="send_again"):
            try:
                auth.send_verification(email, lang)
                st.info(t("code_sent", lang), icon=":material/mail:")
            except AuthError as error:
                show_error(error.code, lang)
        if st.button(t("back_to_login", lang), type="tertiary", key="to_login"):
            go_to("login")
