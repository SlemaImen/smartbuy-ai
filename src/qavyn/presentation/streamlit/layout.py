"""Page frame shared by the whole app: session, styles, language and footer."""

from html import escape
from pathlib import Path

import streamlit as st

from qavyn.config.translations import LANGUAGES, t
from qavyn.infrastructure import demo
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.brand import BRAND
from qavyn.presentation.streamlit.components.mascot import Pose, mascot_css, robot_html

ASSETS = Path(__file__).resolve().parent / "assets"
REPOSITORY = "https://github.com/SlemaImen/smartbuy-ai"


def init_session() -> str:
    """First line of every personal page: refuse anyone who is not signed in, then give the language."""
    session.require_access()
    return st.session_state.lang


def is_dark() -> bool:
    return getattr(st.context.theme, "type", None) == "dark"


def apply_styles(lang: str) -> None:
    st.html(ASSETS / "styles.css")
    st.html(mascot_css())
    if is_dark():
        st.html(ASSETS / "dark.css")
    if lang == "ar":
        st.html(ASSETS / "rtl.css")


def _change_language(key: str) -> None:
    lang = LANGUAGES[st.session_state[key]]
    st.session_state.lang = lang
    if "store" in st.session_state:
        st.session_state.store.set_preferences({"lang": lang})


def language_selector(lang: str) -> None:
    # One widget per language: at login the browser still holds the visitor's choice, and would
    # report it as a new one that replaces the saved language.
    key = f"language_choice_{lang}"
    with st.container(key="language"):
        st.selectbox(
            "Language", list(LANGUAGES), index=list(LANGUAGES.values()).index(lang),
            key=key, on_change=_change_language, args=(key,), label_visibility="collapsed",
        )


def page_title(title: str, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="page-title"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


# What the robot does while there is nothing to show; elsewhere it pushes its cart.
EMPTY_POSES: dict[str, Pose] = {
    "search": "analyze", "filter_alt_off": "analyze", "cloud_off": "analyze", "verified_user": "analyze",
    "compare": "compare", "compare_arrows": "compare", "notifications": "compare", "recommend": "recommend",
}


def empty_state(title: str, text: str = "", icon: str = "search") -> None:
    """Nothing to show yet: the robot says so. `icon` names the box, once per page, and picks the pose."""
    with st.container(border=True, key=f"empty-{icon}", horizontal_alignment="center"):
        st.markdown(
            f'<div class="empty">{robot_html("small", pose=EMPTY_POSES.get(icon, "shop"))}<strong>{escape(title)}</strong><p>{escape(text)}</p></div>',
            unsafe_allow_html=True,
        )


def robot_says(text: str, pose: Pose) -> None:
    """A line of text beside the robot."""
    st.markdown(f'<div class="with-robot">{robot_html("tiny", pose=pose)}<p>{escape(text)}</p></div>', unsafe_allow_html=True)


def cheer(key: str):
    """The robot celebrates beside what is written in the returned container."""
    box = st.container(key=f"cheer-{key}", horizontal=True, vertical_alignment="center", gap="medium")
    box.container(width="content").markdown(robot_html("tiny", pose="celebrate"), unsafe_allow_html=True)
    return box.container()


def how_it_works(lang: str) -> None:
    steps = "".join(
        f'<li><b>{n}</b><div><strong>{escape(t(f"step_{s}", lang))}</strong>'
        f'<span>{escape(t(f"step_r_{s}", lang))}</span></div></li>'
        for n, s in enumerate(("describe", "compare", "decide", "buy"), 1)
    )
    st.subheader(t("how_it_works", lang), anchor=False)
    st.markdown(f'<ol class="steps">{steps}</ol>', unsafe_allow_html=True)


def demo_notice(lang: str) -> None:
    if demo.enabled():
        st.markdown(
            f'<div class="mode sandbox" role="note"><strong>{escape(t("demo_title", lang))}</strong>'
            f'<span>{escape(t("demo_help", lang, n=demo.visitor_limit()))}</span></div>', unsafe_allow_html=True,
        )


def footer(lang: str) -> None:
    st.markdown(
        '<div class="site-footer">'
        f'<div><strong>{BRAND}</strong>{escape(t("tagline", lang))} {escape(t("motto", lang))}</div>'
        f'<div><strong>{escape(t("footer_buying", lang))}</strong>{escape(t("no_purchase", lang))}</div>'
        f'<div><strong>{escape(t("footer_project", lang))}</strong>{escape(t("footer_sources", lang))} '
        f'<a href="{REPOSITORY}" target="_blank" rel="noopener">GitHub</a></div></div>',
        unsafe_allow_html=True,
    )
