"""The login session as Streamlit sees it.

The server-side state holds the session identifier, never a token. The browser only gets an
HttpOnly cookie, set by server.py, which scripts cannot read.
"""

import os

import streamlit as st

from qavyn.application.services.auth_service import AuthService
from qavyn.config.translations import DEFAULT_LANG
from qavyn.domain.entities.user import User
from qavyn.infrastructure import demo
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.sqlite.database import user_database_path
from qavyn.security.access_control import AccessDenied, Permission, require

COOKIE = "qavyn_session"
COOKIE_ROUTE = "/account/cookie"


def cookies_available() -> bool:
    """Whether the app was started through server.py, which can set the cookie."""
    return os.getenv("QAVYN_COOKIES") == "1"


def start() -> tuple[str, User | None]:
    """Run first, on every rerun: who is there, their data, and their language."""
    state, user = st.session_state, None
    if demo.enabled():
        if "store" not in state:
            state.store = MemoryStore(demo.new_visitor())
            state.setdefault("lang", state.store.preferences().get("lang", DEFAULT_LANG))
        demo.enter(state.store.path.stem)
    else:
        user = current_user()
        if user and state.get("owner") != user.id:
            _open_space(user)
    state.setdefault("lang", DEFAULT_LANG)
    state.setdefault("current_result", None)
    state.setdefault("compare", {})
    return state.lang, user


def current_user() -> User | None:
    """The signed-in person, checked again in the account store at each call."""
    if demo.enabled():
        return None  # the public demo has visitors, not accounts
    state, auth = st.session_state, AuthService()
    user = auth.user_of(state.get("auth_session"))
    if user is None:
        if "auth_session" in state:
            clear()  # logged out elsewhere, expired, or closed by an administrator
        token = st.context.cookies.get(COOKIE)
        restored = auth.restore(token) if token else None
        user = auth.user_of(restored)
        if user:
            state.auth_session = restored
    return user


def _open_space(user: User) -> None:
    state = st.session_state
    if "owner" in state:
        session = state.auth_session
        clear()
        state.auth_session = session
    state.owner = user.id
    state.store = MemoryStore(user_database_path(user.id))
    saved = state.store.preferences().get("lang")
    if saved:
        state.lang = saved
    elif "lang" in state:
        state.store.set_preferences({"lang": state.lang})


def require_access(permission: Permission = Permission.SHOP) -> None:
    """Second check, inside the page itself: it stops here if the person may not see it."""
    if demo.enabled() and permission == Permission.SHOP:
        return
    try:
        user = require(current_user(), permission)
    except AccessDenied:
        st.switch_page(st.session_state.pages["login"])
    if st.session_state.get("owner") != user.id:
        st.rerun()


def sign_in(email: str, password: str, remember: bool) -> None:
    """Raises AuthError. The caller reruns the app afterwards."""
    st.session_state.auth_session, ticket = AuthService().login(email, password, remember)
    if cookies_available():
        st.session_state.cookie_ticket = ticket


def sign_out() -> None:
    session = st.session_state.get("auth_session")
    if session:
        AuthService().logout(session)
    clear()
    st.session_state.forget_cookie = cookies_available()


def clear() -> None:
    """Drop everything that belongs to the person: data, conversation, form fields, session."""
    lang = st.session_state.get("lang", DEFAULT_LANG)
    for key in list(st.session_state):
        del st.session_state[key]
    st.session_state.lang = lang


def update_cookie() -> None:
    """Have the browser fetch its cookie, or drop it. The ticket works once, for a minute."""
    ticket = st.session_state.pop("cookie_ticket", None)
    if ticket:
        _request("POST", f"'X-Qavyn-Ticket': '{ticket}'")
    elif st.session_state.pop("forget_cookie", False):
        _request("DELETE", "'X-Qavyn-Ticket': ''")


def _request(method: str, header: str) -> None:
    st.html(
        f"<script>fetch('{COOKIE_ROUTE}', {{method: '{method}', headers: {{{header}}}, "
        "credentials: 'same-origin', keepalive: true})</script>", unsafe_allow_javascript=True,
    )
