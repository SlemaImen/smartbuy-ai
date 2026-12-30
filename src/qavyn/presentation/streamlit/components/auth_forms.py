"""Frame, messages and fields shared by the account pages."""

from html import escape

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.policies.account_policy import MAX_EMAIL, MAX_PASSWORD, clean_email, password_problem, password_strength
from qavyn.presentation.streamlit.components.mascot import robot_html

PROMISES = ("ben_compare", "ben_deals", "ben_watch")


def auth_frame(title: str, subtitle: str, lang: str):
    """The robot on one side, the form on the other. Returns the container of the form."""
    promises = "".join(f"<li>{escape(t(promise, lang))}</li>" for promise in PROMISES)
    with st.container(key="auth"):
        brand, form = st.columns([5, 6], gap="large")
        brand.markdown(
            f'<div class="auth-brand">{robot_html("medium", t("robot_alt", lang))}'
            f'<h2>{escape(t("motto", lang))}</h2><p>{escape(t("auth_brand", lang))}</p><ul>{promises}</ul></div>', unsafe_allow_html=True,
        )
        panel = form.container(key="auth-panel")
        panel.markdown(
            f'<div class="auth-title"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>', unsafe_allow_html=True,
        )
    return panel


def email_field(lang: str, key: str, value: str = "") -> str:
    st.session_state.setdefault(key, value)
    return st.text_input(
        t("email", lang), key=key, type="email", max_chars=MAX_EMAIL, autocomplete="email",
        placeholder=t("email_example", lang), icon=":material/mail:",
    ) or ""


def password_field(label: str, key: str, new: bool = False) -> str:
    """Sent while typing: Tab moves to the eye of the field, and Streamlit would then never send the value."""
    return st.text_input(
        label, key=key, type="password", max_chars=MAX_PASSWORD, autocomplete="new-password" if new else "current-password",
        icon=":material/lock:", live=True,
    ) or ""


def strength_meter(password: str, email: str, lang: str) -> None:
    problem = password_problem(password, email) if password else None
    level = password_strength(password, email) if password else 0
    text = t(f"auth_error_{problem}", lang) if problem else t(f"strength_{level}", lang)
    bars = "".join(f'<i class="{"on" if i < max(level, bool(password)) else ""}"></i>' for i in range(4))
    st.markdown(
        f'<div class="strength level-{level}" role="status"><div>{bars}</div><span>{escape(text)}</span></div>',
        unsafe_allow_html=True,
    )


def email_problem(email: str, lang: str) -> None:
    if email and not clean_email(email):
        st.caption(f":material/error: {t('auth_error_email', lang)}")


def show_error(code: str, lang: str) -> None:
    st.error(t(f"auth_error_{code}", lang), icon=":material/error:")


def announce(lang: str) -> None:
    """The message another page left for this one."""
    key = st.session_state.pop("auth_notice", None)
    if key:
        st.success(t(key, lang), icon=":material/check_circle:")
