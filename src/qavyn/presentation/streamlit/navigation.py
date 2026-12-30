"""The pages of the app, who may open them, the menu, and moving from one to another."""

from pathlib import Path

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.entities.user import User
from qavyn.infrastructure import demo
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.presentation.streamlit.layout import ASSETS, is_dark
from qavyn.security.access_control import Permission, allowed

# Not "pages": Streamlit bypasses the router on direct links when a folder of that name sits next to the app.
VIEWS = Path(__file__).resolve().parent / "views"

PAGES = {
    "landing": ("landing.py", "nav_home", ":material/home:"),
    "login": ("login.py", "sign_in", ":material/login:"),
    "register": ("register.py", "sign_up", ":material/person_add:"),
    "verify": ("verify.py", "verify_title", ":material/mark_email_read:"),
    "recover": ("recover.py", "recover_title", ":material/lock_reset:"),
    "dashboard": ("dashboard.py", "nav_dashboard", ":material/space_dashboard:"),
    "discover": ("discover.py", "nav_discover", ":material/travel_explore:"),
    "assistant": ("assistant.py", "nav_assistant", ":material/smart_toy:"),
    "compare": ("comparison.py", "nav_compare", ":material/compare_arrows:"),
    "promotions": ("promotions.py", "nav_promotions", ":material/sell:"),
    "recommendations": ("recommendations.py", "nav_recommendations", ":material/recommend:"),
    "trust": ("trust.py", "nav_trust", ":material/verified_user:"),
    "prices": ("price_watch.py", "nav_wishlist", ":material/favorite:"),
    "history": ("history.py", "nav_history", ":material/history:"),
    "cart": ("cart.py", "nav_cart", ":material/shopping_cart:"),
    "orders": ("orders.py", "nav_orders", ":material/receipt_long:"),
    "stats": ("insights.py", "nav_stats", ":material/monitoring:"),
    "profile": ("profile.py", "nav_profile", ":material/person:"),
    "preferences": ("preferences.py", "nav_settings", ":material/settings:"),
    "admin": ("admin.py", "nav_admin", ":material/admin_panel_settings:"),
}
PUBLIC = ("landing", "login", "register", "verify", "recover")

MENU = {
    "": ("dashboard", "assistant", "discover", "recommendations", "promotions", "compare", "prices", "cart", "profile", "preferences"),
    "menu_more": ("trust", "history", "orders", "stats", "admin"),
}


def is_open(user: User | None) -> bool:
    """Whether the personal pages are available: to a signed-in person, or to a visitor of the public demo."""
    return user is not None or demo.enabled()


def navigation(lang: str, user: User | None):
    opened, names = is_open(user), list(PAGES)
    if not allowed(user, Permission.MANAGE_USERS):
        names.remove("admin")
    if demo.enabled():
        names.remove("profile")
    listed = [name for group in MENU.values() for name in group if name in names] if opened else []
    home, counts = ("dashboard" if user else "assistant" if opened else "landing"), {}
    if opened:
        store = st.session_state.store
        counts = {"compare": len(st.session_state.compare), "prices": len(store.alerts()),
                  "cart": len(PurchaseStore(store.path).cart())}
    pages = {}
    for name in names:
        file, label, icon = PAGES[name]
        title = t(label, lang) + (f" ({counts[name]})" if counts.get(name) else "")
        pages[name] = st.Page(
            VIEWS / file, title=title, icon=icon, default=name == home, visibility="visible" if name in listed else "hidden",
        )
    st.session_state.pages = pages
    if not opened:
        page = st.navigation(list(pages.values()), position="hidden")
        # Beside a login form, the logo sits on the navy panel.
        on_navy = is_dark() or page.url_path != pages["landing"].url_path
        st.logo(ASSETS / ("logo-dark.svg" if on_navy else "logo.svg"), size="large")
        return page
    # The sidebar is navy in both modes; once folded, the logo sits on the page.
    st.logo(ASSETS / "logo-dark.svg", size="large", icon_image=ASSETS / ("logo-dark.svg" if is_dark() else "logo.svg"))
    menu = {t(group, lang) if group else "": [pages[name] for name in group_names if name in pages]
            for group, group_names in MENU.items()}
    menu[""] += [pages[name] for name in names if name not in listed]
    return st.navigation(menu, position="sidebar", expanded=True)


def redirect(page, user: User | None) -> None:
    """Personal pages lead to the login page, and login pages to the dashboard once signed in."""
    pages = st.session_state.pages
    name = next(name for name, known in pages.items() if known.url_path == page.url_path)
    if name in PUBLIC and is_open(user):
        go_to(st.session_state.pop("after_login", None) or ("dashboard" if user else "assistant"))
    elif name not in PUBLIC and not is_open(user):
        st.session_state.after_login = name
        go_to("login")


def go_to(name: str) -> None:
    pages = st.session_state.pages
    st.switch_page(pages.get(name) or pages["dashboard"])
