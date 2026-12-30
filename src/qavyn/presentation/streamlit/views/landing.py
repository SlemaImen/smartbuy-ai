"""Public home page: what QAVYN does, and the way in."""

from html import escape

import streamlit as st

from qavyn.config.translations import t
from qavyn.presentation.streamlit.components.mascot import robot_html
from qavyn.presentation.streamlit.layout import how_it_works
from qavyn.presentation.streamlit.navigation import go_to

BENEFITS = (
    ("compare", "balance"), ("explain", "lightbulb"), ("deals", "sell"),
    ("watch", "trending_down"), ("control", "shield_lock"), ("languages", "translate"),
)

lang = st.session_state.lang


def ways_in(key: str) -> None:
    with st.container(key=f"cta-{key}", horizontal=True, gap="small"):
        if st.button(t("start_shopping", lang), type="primary", icon=":material/arrow_forward:", key=f"{key}_register"):
            go_to("register")
        if st.button(t("have_account", lang), key=f"{key}_login"):
            go_to("login")


with st.container(key="landing-hero"):
    words, picture = st.columns([6, 5], gap="large", vertical_alignment="center")
    with words:
        st.markdown(
            f'<div class="landing-title"><span class="eyebrow">{escape(t("land_eyebrow", lang))}</span>'
            f'<h1>{escape(t("hero_start", lang))}</h1><p>{escape(t("land_text", lang))}</p></div>', unsafe_allow_html=True,
        )
        ways_in("hero")
        st.caption(t("land_note", lang))
    picture.markdown(
        f'<div class="stage">{robot_html("large", t("robot_alt", lang))}'
        f'<div class="bubble">{escape(t("land_hello", lang))}</div></div>', unsafe_allow_html=True,
    )

st.subheader(t("land_benefits", lang), anchor=False)
with st.container(key="benefits"):
    for name, icon in BENEFITS:
        with st.container(key=f"benefit-{name}"):
            st.markdown(f":material/{icon}:")
            st.markdown(f"**{t(f'ben_{name}', lang)}**")
            st.caption(t(f"ben_{name}_text", lang))

how_it_works(lang)

with st.container(key="landing-end"):
    st.markdown(
        f'<div class="landing-end">{robot_html("small")}<h2>{escape(t("land_end", lang))}</h2></div>', unsafe_allow_html=True,
    )
    ways_in("end")
