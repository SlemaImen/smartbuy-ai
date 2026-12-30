"""Registration."""

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.config.translations import t
from qavyn.domain.policies.account_policy import MAX_NAME
from qavyn.presentation.streamlit.components.auth_forms import (
    auth_frame, email_field, email_problem, password_field, show_error, strength_meter,
)
from qavyn.presentation.streamlit.navigation import go_to

lang = st.session_state.lang
auth = AuthService()

with auth_frame(t("register_title", lang), t("register_text", lang), lang):
    if auth.registration_open:
        # Not a form: the strength of the password is shown while it is typed.
        name = st.text_input(t("full_name", lang), key="new_name", max_chars=MAX_NAME, autocomplete="name", icon=":material/person:")
        email = email_field(lang, "new_email")
        email_problem(email, lang)
        password = password_field(t("password", lang), "new_password", new=True)
        strength_meter(password, email, lang)
        confirmation = password_field(t("password_again", lang), "new_password_again", new=True)
        if confirmation and confirmation != password:
            st.caption(f":material/error: {t('auth_error_mismatch', lang)}")
        with st.expander(t("terms_title", lang), icon=":material/gavel:"):
            st.markdown(t("terms_text", lang))
        accepted = st.checkbox(t("terms_accept", lang), key="new_terms")
        if st.button(t("sign_up", lang), type="primary", width="stretch", key="create_account"):
            try:
                user = auth.register(name, email, password, confirmation, accepted)
            except AuthError as error:
                show_error(error.code, lang)
            else:
                st.session_state.known_email = user.email
                if auth.email_enabled:
                    auth.send_verification(user.email, lang)
                    go_to("verify")
                st.session_state.auth_notice = "registered"
                go_to("login")
    else:
        st.info(t("auth_error_closed", lang), icon=":material/lock:")
    if st.button(t("have_account", lang), type="tertiary", key="to_login"):
        go_to("login")
