"""Page frame shared by the whole app: session, styles, language, navigation and footer."""

from html import escape
from pathlib import Path

import streamlit as st

from tools.memory_store import MemoryStore
from tools.purchase_store import PurchaseStore
from config.translations import LANGUAGES, t
from services import demo

UI_DIR = Path(__file__).resolve().parent
REPOSITORY = "https://github.com/SlemaImen/smartbuy-ai"

PAGES = {
    "dashboard": ("7_Tableau_de_bord.py", "nav_dashboard", ":material/space_dashboard:"),
    "assistant": ("1_Assistant_AI.py", "nav_assistant", ":material/auto_awesome:"),
    "discover": ("0_Decouvrir.py", "nav_discover", ":material/travel_explore:"),
    "compare": ("2_Comparaison.py", "nav_compare", ":material/compare_arrows:"),
    "recommendations": ("5_Recommandations.py", "nav_recommendations", ":material/recommend:"),
    "prices": ("4_Suivi_des_prix.py", "nav_prices", ":material/notifications:"),
    "trust": ("6_Confiance.py", "nav_trust", ":material/verified_user:"),
    "cart": ("8_Panier.py", "nav_cart", ":material/shopping_cart:"),
    "orders": ("9_Commandes.py", "nav_orders", ":material/receipt_long:"),
    "stats": ("10_Statistiques.py", "nav_stats", ":material/monitoring:"),
    "preferences": ("3_Preferences.py", "preferences", ":material/tune:"),
}


# Menu: links of the first group stay visible, the others open as lists.
MENU = {
    "": ("assistant", "dashboard", "cart"),
    "menu_explore": ("discover", "compare", "recommendations", "trust"),
    "menu_mine": ("prices", "orders", "stats", "preferences"),
}


def init_session() -> str:
    """Create the shared session state on first use and return the active language."""
    if "store" not in st.session_state:
        st.session_state.store = MemoryStore(demo.new_visitor() if demo.enabled() else None)
        st.session_state.lang = st.session_state.store.preferences().get("lang", "fr")
    if demo.enabled():
        demo.enter(st.session_state.store.path.stem)
    st.session_state.setdefault("current_result", None)
    st.session_state.setdefault("compare", {})
    return st.session_state.lang


def is_dark() -> bool:
    return getattr(st.context.theme, "type", None) == "dark"


def apply_styles(lang: str) -> None:
    st.html(UI_DIR / "styles.css")
    if is_dark():
        st.html(UI_DIR / "dark.css")
    if lang == "ar":
        st.html(
            '<style>[data-testid="stMainBlockContainer"], [data-testid="stDialog"]'
            "{direction: rtl; text-align: right;}"
            '[data-testid="stMain"] :is([data-testid="stElementContainer"], [data-testid="stMarkdown"], '
            '[data-testid="stCaptionContainer"]), [data-testid="stDialog"] [data-testid="stMarkdown"]'
            "{text-align: right;}"
            '[data-testid="stChatMessageContent"], [data-testid="stChatMessageContent"] '
            ':is([data-testid="stMarkdownContainer"], p, li, div) {text-align: right;}'
            '[data-testid="stChatInputTextArea"] {direction: rtl;}</style>'
        )


def _change_language() -> None:
    lang = LANGUAGES[st.session_state.language_choice]
    st.session_state.lang = lang
    st.session_state.store.set_preferences({"lang": lang})


def language_selector(lang: str) -> None:
    with st.container(key="language"):
        st.selectbox(
            "Language", list(LANGUAGES), index=list(LANGUAGES.values()).index(lang),
            key="language_choice", on_change=_change_language, label_visibility="collapsed",
        )


def navigation(lang: str):
    counts = {"compare": len(st.session_state.compare), "prices": len(st.session_state.store.alerts()),
              "cart": len(PurchaseStore(st.session_state.store.path).cart())}
    pages = {}
    for name, (file, label, icon) in PAGES.items():
        title = t(label, lang) + (f" ({counts[name]})" if counts.get(name) else "")
        pages[name] = st.Page(UI_DIR / "views" / file, title=title, icon=icon, default=name == "assistant")
    st.session_state.pages = pages
    st.logo(UI_DIR / ("logo-dark.svg" if is_dark() else "logo.svg"), size="large")
    menu = {t(group, lang) if group else "": [pages[name] for name in names] for group, names in MENU.items()}
    return st.navigation(menu, position="top")


def go_to(name: str) -> None:
    st.switch_page(st.session_state.pages[name])


def page_title(title: str, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="page-title"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, text: str = "", icon: str = "search") -> None:
    with st.container(border=True, key=f"empty-{icon}", horizontal_alignment="center"):
        st.markdown(f"# :material/{icon}:")
        st.markdown(
            f'<div class="empty"><strong>{escape(title)}</strong><p>{escape(text)}</p></div>',
            unsafe_allow_html=True,
        )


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
        f'<div><strong>Shopilot</strong>{escape(t("tagline", lang))} {escape(t("motto", lang))}</div>'
        f'<div><strong>{escape(t("footer_buying", lang))}</strong>{escape(t("no_purchase", lang))}</div>'
        f'<div><strong>{escape(t("footer_project", lang))}</strong>{escape(t("footer_sources", lang))} '
        f'<a href="{REPOSITORY}" target="_blank" rel="noopener">GitHub</a></div></div>',
        unsafe_allow_html=True,
    )
