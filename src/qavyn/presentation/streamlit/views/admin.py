"""Administration. Every read and every action is checked again by UserAdministration."""

from datetime import datetime

import streamlit as st

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.application.use_cases.manage_users import UserAdministration
from qavyn.config.translations import t
from qavyn.domain.entities.user import ROLES
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.auth_forms import show_error
from qavyn.presentation.streamlit.components.products import plain
from qavyn.presentation.streamlit.components.purchase import tiles
from qavyn.presentation.streamlit.layout import page_title
from qavyn.security.access_control import AccessDenied, Permission

PER_PAGE = 20

session.require_access(Permission.MANAGE_USERS)
lang = st.session_state.lang
auth = AuthService()
admin = UserAdministration(auth, st.session_state.auth_session)
me = session.current_user()


def act(action, *values) -> None:
    try:
        action(*values)
        st.session_state.admin_notice = None
    except AuthError as error:
        st.session_state.admin_notice = error.code
    except AccessDenied:
        pass  # the role was lost meanwhile: the page itself sends the person away


def change_role(user_id: str) -> None:
    act(admin.set_role, user_id, st.session_state[f"role_{user_id}"])
    del st.session_state[f"role_{user_id}"]  # shows what was really stored


def change_registration() -> None:
    act(admin.set_registration, st.session_state.registration)


page_title(t("nav_admin", lang), t("admin_text", lang))
if st.session_state.get("admin_notice"):
    show_error(st.session_state.pop("admin_notice"), lang)

stats = admin.statistics()
tiles([
    (t("admin_users", lang), str(stats.users)), (t("admin_new", lang), str(stats.new_users)),
    (t("admin_active", lang), str(stats.active)), (t("admin_disabled", lang), str(stats.disabled)),
    (t("stats_searches", lang), str(stats.searches)), (t("admin_favorites", lang), str(stats.favorites)),
    (t("saved_comparisons", lang), str(stats.comparisons)), (t("admin_orders", lang), str(stats.orders)),
])

with st.container(border=True, key="panel-registration"):
    st.toggle(t("admin_registration", lang), value=auth.registration_open, key="registration", on_change=change_registration)
    st.caption(t("admin_email_on" if auth.email_enabled else "admin_email_off", lang))

st.subheader(t("admin_accounts", lang), anchor=False)
search = st.text_input(t("admin_search", lang), key="admin_search", icon=":material/search:", max_chars=100) or ""
found = admin.users(search)
last = max((len(found) - 1) // PER_PAGE, 0)
number = st.number_input(t("page_number", lang, total=last + 1), 1, last + 1, key="admin_page", width=180) if last else 1
if not found:
    st.caption(t("admin_none", lang))
for user in found[(number - 1) * PER_PAGE:number * PER_PAGE]:
    with st.container(border=True, key=f"recent-user-{user.id}"):
        info, role, state = st.columns([5, 2, 2], vertical_alignment="center")
        info.markdown(f"**{plain(user.name)}**" + (f" · {t('admin_you', lang)}" if user.id == me.id else ""))
        info.caption(
            f"{plain(user.email)} · {datetime.fromtimestamp(user.created_at):%Y-%m-%d}"
            + (f" · **{t('admin_closed', lang)}**" if user.disabled else "")
        )
        role.selectbox(
            t("role", lang), ROLES, index=ROLES.index(user.role), key=f"role_{user.id}", disabled=user.id == me.id,
            format_func=lambda r: t(f"role_{r}", lang), label_visibility="collapsed", on_change=change_role, args=(user.id,),
        )
        state.button(
            t("admin_reopen" if user.disabled else "admin_close", lang), key=f"state_{user.id}", disabled=user.id == me.id,
            on_click=act, args=(admin.set_disabled, user.id, not user.disabled), width="stretch",
        )
