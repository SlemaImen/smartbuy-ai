"""Forgotten password: a code by email, then a new password."""

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.auth_forms import (
    auth_frame, email_field, password_field, show_error, strength_meter,
)
from qavyn.presentation.streamlit.navigation import go_to

lang = st.session_state.lang
auth = AuthService()

with auth_frame(t("recover_title", lang), t("recover_text" if auth.email_enabled else "recover_no_email", lang), lang):
    email = email_field(lang, "recover_email", st.session_state.get("known_email", ""))
    if auth.email_enabled and st.button(t("send_code", lang), type="primary", width="stretch", key="send_code"):
        try:
            auth.send_recovery(email, lang)
            st.session_state.recover_sent = True
        except AuthError as error:
            show_error(error.code, lang)
    if st.session_state.get("recover_sent"):
        st.info(t("code_sent", lang), icon=":material/mail:")
    # Without an email server, the owner of the application can still give a code.
    if st.session_state.get("recover_sent") or not auth.email_enabled:
        code = st.text_input(t("code", lang), key="recover_code", max_chars=12, autocomplete="one-time-code", icon=":material/pin:")
        password = password_field(t("new_password", lang), "recover_password", new=True)
        strength_meter(password, email, lang)
        confirmation = password_field(t("password_again", lang), "recover_password_again", new=True)
        if st.button(t("change_password", lang), type="primary", width="stretch", key="reset_password"):
            try:
                auth.reset_password(email, code, password, confirmation)
            except AuthError as error:
                show_error(error.code, lang)
            else:
                st.session_state.pop("recover_sent", None)
                st.session_state.update(known_email=email, auth_notice="password_changed")
                go_to("login")
    if st.button(t("back_to_login", lang), type="tertiary", key="to_login"):
        go_to("login")
