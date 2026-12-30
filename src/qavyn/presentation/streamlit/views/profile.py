"""The person's own account: identity, password and what is kept for them."""

from datetime import datetime
from html import escape

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.config.translations import t
from qavyn.domain.policies.account_policy import MAX_NAME
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.auth_forms import password_field, show_error, strength_meter
from qavyn.presentation.streamlit.components.purchase import tiles
from qavyn.presentation.streamlit.components.sidebar import avatar_html
from qavyn.presentation.streamlit.layout import init_session, page_title
from qavyn.presentation.streamlit.navigation import go_to

lang = init_session()
auth, user, store = AuthService(), session.current_user(), st.session_state.store
if user is None:  # the public demo has no accounts
    go_to("assistant")

page_title(t("nav_profile", lang), t("profile_text", lang))
notice = st.session_state.pop("profile_notice", None)
if notice:
    st.success(t(notice, lang), icon=":material/check_circle:")

badges = [t(f"role_{user.role}", lang)] + ([t("email_verified", lang)] if user.verified else [])
st.markdown(
    f'<div class="identity-card">{avatar_html(user)}<div><h2>{escape(user.name)}</h2><p>{escape(user.email)}</p>'
    f'<div class="product-badges">{"".join(f"<span class='badge badge-ai'>{escape(b)}</span>" for b in badges)}</div>'
    f'<p>{escape(t("member_since", lang, date=f"{datetime.fromtimestamp(user.created_at):%Y-%m-%d}"))}</p></div></div>',
    unsafe_allow_html=True,
)
counts = store.counts()
tiles([
    (t("stats_searches", lang), str(counts["history"])), (t("nav_wishlist", lang), str(counts["favorites"])),
    (t("saved_comparisons", lang), str(counts["comparisons"])), (t("nav_orders", lang), str(PurchaseStore(store.path).count_orders())),
])

with st.container(border=True, key="panel-identity"), st.form("identity", border=False):
    st.subheader(t("personal_info", lang), anchor=False)
    name = st.text_input(t("full_name", lang), value=user.name, max_chars=MAX_NAME, key="profile_name")
    if st.form_submit_button(t("save", lang), type="primary"):
        try:
            auth.rename(st.session_state.auth_session, name)
        except AuthError as error:
            show_error(error.code, lang)
        else:
            st.session_state.profile_notice = "profile_saved"
            st.rerun()

with st.container(border=True, key="panel-password"):
    st.subheader(t("change_password", lang), anchor=False)
    current = password_field(t("current_password", lang), "profile_current")
    password = password_field(t("new_password", lang), "profile_password", new=True)
    strength_meter(password, user.email, lang)
    confirmation = password_field(t("password_again", lang), "profile_password_again", new=True)
    st.caption(t("password_sessions", lang))
    if st.button(t("change_password", lang), type="primary", key="change_password"):
        try:
            auth.change_password(st.session_state.auth_session, current, password, confirmation)
        except AuthError as error:
            show_error(error.code, lang)
        else:
            for key in ("profile_current", "profile_password", "profile_password_again"):
                del st.session_state[key]
            st.session_state.profile_notice = "password_changed"
            st.rerun()
