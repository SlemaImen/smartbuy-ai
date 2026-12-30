"""Registration, login, private pages and administration, through the real entry point."""

import pytest
from streamlit.testing.v1 import AppTest

from qavyn.application.services import auth_service
from qavyn.application.services.auth_service import AuthService
from qavyn.config.translations import DEFAULT_LANG, LANGUAGES, t
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.sqlite.database import user_database_path
from qavyn.presentation.streamlit import session
from tests.e2e.test_ui_pages import ACCOUNT_PAGES, PAGES, STREAMLIT, _result, offers, press, shown, sign_in  # noqa: F401
from tests.security.test_accounts import Outbox

PASSWORD = "Correct-horse-9"
PUBLIC = sorted(f"views/{name}" for name in ACCOUNT_PAGES - {"profile.py", "admin.py"})


@pytest.fixture(autouse=True)
def real_databases(monkeypatch, one_database):
    """Here each account keeps its own database, as in the real app."""
    monkeypatch.setattr(session, "user_database_path", user_database_path)


def visitor(page=None, **state):
    app = AppTest.from_file(str(STREAMLIT / "app.py"), default_timeout=20)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return app.switch_page(page).run() if page else app


def member(page=None, name="ada", role="user"):
    app = AppTest.from_file(str(STREAMLIT / "app.py"), default_timeout=20)
    app.person = sign_in(app, name, role)
    app.run()
    assert not app.exception
    return app.switch_page(page).run() if page else app


def on_login_page(app) -> bool:
    return any(field.key == "login_password" for field in app.text_input)


def errors(app) -> str:
    return " ".join(e.value for e in app.error)


@pytest.mark.parametrize("lang", LANGUAGES.values())
def test_account_pages_in_each_language(lang):
    for page in PUBLIC:
        assert not visitor(page, lang=lang).exception, page
    for page in ("views/profile.py", "views/admin.py"):
        app = AppTest.from_file(str(STREAMLIT / "app.py"), default_timeout=20)
        app.session_state["lang"] = lang
        sign_in(app, role="admin")
        app = app.run().switch_page(page).run()
        assert not app.exception and app.session_state["lang"] == lang, page


def test_register_log_in_and_log_out():
    app = visitor()
    assert t("land_text", "fr") in shown(app).replace("&#x27;", "'") and "store" not in app.session_state
    app.button(key="hero_register").click().run()
    app.text_input(key="new_name").set_value("Ada Lovelace")
    app.text_input(key="new_email").set_value("ada@example.com")
    app.text_input(key="new_password").set_value(PASSWORD)
    app.text_input(key="new_password_again").set_value(PASSWORD)
    app.button(key="create_account").click().run()
    assert t("auth_error_terms", "fr") in errors(app)
    app.checkbox(key="new_terms").check()
    app.button(key="create_account").click().run()
    assert on_login_page(app) and app.success and app.text_input(key="login_email").value == "ada@example.com"
    app.text_input(key="login_password").set_value("wrong")
    press(app, t("sign_in", "fr"))
    assert on_login_page(app) and t("auth_error_credentials", "fr") in errors(app)
    app.text_input(key="login_password").set_value(PASSWORD)
    press(app, t("sign_in", "fr"))
    assert not app.exception and t("welcome_name", "fr", name="Ada") in shown(app)
    app.button(key="logout").click().run()
    assert not app.exception and "store" not in app.session_state and "auth_session" not in app.session_state
    assert "Ada" not in shown(app)


@pytest.mark.parametrize("page", [*PAGES, "views/profile.py"])
def test_private_pages_ask_a_visitor_to_log_in(page):
    app = visitor(page)
    assert not app.exception and on_login_page(app) and "store" not in app.session_state


def test_the_page_asked_for_opens_after_the_login():
    member()  # creates the account
    app = visitor("views/history.py")
    app.text_input(key="login_email").set_value("ada@example.com")
    app.text_input(key="login_password").set_value(PASSWORD)
    press(app, t("sign_in", "fr"))
    assert not app.exception and app.button(key="history_start")


def test_session_survives_navigation_and_reruns_but_not_its_end():
    app = member("views/discover.py")
    app.run().switch_page("views/profile.py").run()
    assert not app.exception and "ada@example.com" in shown(app)
    AuthService().logout(app.session_state["auth_session"])
    app.run()
    assert on_login_page(app) and "ada@example.com" not in shown(app)


def test_cookie_restores_the_session(monkeypatch):
    app = member()
    auth = AuthService()
    token, _ = auth.redeem(auth.login("ada@example.com", PASSWORD)[1])

    class Browser:
        cookies = {session.COOKIE: token}

    class Forged:
        cookies = {session.COOKIE: app.session_state["auth_session"]}  # an identifier is not a token

    monkeypatch.setattr(type(session.st.context), "cookies", property(lambda self: Forged.cookies))
    assert "store" not in visitor().session_state
    monkeypatch.setattr(type(session.st.context), "cookies", property(lambda self: Browser.cookies))
    assert t("welcome_name", "fr", name="Ada") in shown(visitor())


def test_two_people_do_not_see_each_other():
    ada, bob = member(name="ada"), member("views/price_watch.py", name="bob")
    product = _result()["recommendations"][0]
    ada.session_state["store"].add_favorite(product)
    assert product["name"] in shown(ada.switch_page("views/price_watch.py").run())
    assert product["name"] not in shown(bob.run())
    # The same browser tab, used by someone else: nothing of the first person remains.
    sign_in(ada, "bob")
    ada.session_state["current_result"] = _result()
    ada.run()
    assert ada.session_state["current_result"] is None and product["name"] not in shown(ada)
    assert ada.session_state["store"].path == user_database_path(bob.person.id)


def test_administration_is_closed_to_users():
    app = member("views/profile.py")
    assert "admin" not in app.session_state["pages"]
    # Claiming to be an administrator in the interface changes nothing.
    app.session_state["role"] = "admin"
    app.run()
    assert "admin" not in app.session_state["pages"]
    demoted = member("views/admin.py", "boss", "admin")
    assert t("admin_accounts", "fr") in " ".join(s.value for s in demoted.subheader)
    AuthService().store.set_role(app.person.id, "admin")
    AuthService().store.set_role(demoted.person.id, "user")
    demoted.run()
    assert not demoted.subheader or t("admin_accounts", "fr") not in [s.value for s in demoted.subheader]


def test_administrator_manages_accounts():
    ada = member(name="ada")
    app = member("views/admin.py", "boss", "admin")
    assert app.selectbox(key=f"role_{app.person.id}").disabled and app.button(key=f"state_{app.person.id}").disabled
    app.button(key=f"state_{ada.person.id}").click().run()
    assert not app.exception and AuthService().store.user(ada.person.id).disabled
    assert on_login_page(ada.run())
    app.button(key=f"state_{ada.person.id}").click().run()
    app.selectbox(key=f"role_{ada.person.id}").set_value("admin").run()
    assert not app.exception and AuthService().store.user(ada.person.id).role == "admin"
    app.toggle(key="registration").set_value(False).run()
    assert not app.exception and not any(b.key == "create_account" for b in visitor("views/register.py").button)


def test_profile_changes():
    app = member("views/profile.py")
    app.text_input(key="profile_name").set_value("Ada King")
    press(app, t("save", "fr"))
    assert not app.exception and app.success and "Ada King" in shown(app)
    for key, value in (("current", "wrong"), ("password", "Another-secret-7"), ("password_again", "Another-secret-7")):
        app.text_input(key=f"profile_{key}").set_value(value)
    app.button(key="change_password").click().run()
    assert t("auth_error_current_password", "fr") in errors(app)
    app.text_input(key="profile_current").set_value(PASSWORD)
    app.button(key="change_password").click().run()
    assert not app.exception and app.success and AuthService().login("ada@example.com", "Another-secret-7")


def test_recovery_and_verification_by_email(monkeypatch):
    outbox = Outbox()
    monkeypatch.setattr(auth_service, "Mailer", lambda: outbox)

    class Now:
        def __init__(self, target, args, daemon):
            self.start = lambda: target(*args)

    monkeypatch.setattr(auth_service, "threading", type("T", (), {"Thread": Now}))
    AuthService().register("Ada", "ada@example.com", PASSWORD, PASSWORD, True)
    app = visitor("views/login.py")
    app.text_input(key="login_email").set_value("ada@example.com")
    app.text_input(key="login_password").set_value(PASSWORD)
    press(app, t("sign_in", "fr"))
    app.text_input(key="verify_code").set_value(outbox.code())
    press(app, t("verify_button", "fr"))
    assert not app.exception and on_login_page(app) and app.success

    app.button(key="to_recover").click().run()
    app.button(key="send_code").click().run()
    for key, value in (("code", outbox.code()), ("password", "Another-secret-7"), ("password_again", "Another-secret-7")):
        app.text_input(key=f"recover_{key}").set_value(value)
    app.button(key="reset_password").click().run()
    assert not app.exception and on_login_page(app) and AuthService().login("ada@example.com", "Another-secret-7")


def test_dashboard_search_and_saved_comparison():
    app = member()
    app.text_input(key="dash_query").set_value("smartphone max 900 euros")
    press(app, t("start_shopping", "fr"))
    assert not app.exception and app.chat_input and app.session_state["current_result"]["recommendations"]
    app.switch_page("views/comparison.py").run()
    app.button(key="save_comparison").click().run()
    saved = MemoryStore(user_database_path(app.person.id)).comparisons()
    assert not app.exception and len(saved) == 1 and len(saved[0]["products"]) == 3
    app.switch_page("views/history.py").run()
    app.button(key=f"compare_again_{saved[0]['id']}").click().run()
    assert not app.exception and any("compare-scroll" in m.value for m in app.markdown)
    app.switch_page("views/history.py").run()
    app.button(key=f"compare_remove_{saved[0]['id']}").click().run()
    assert not app.exception and MemoryStore(user_database_path(app.person.id)).comparisons() == []
    app.button(key="open_0").click().run()
    assert not app.exception and "product-img" in shown(app)


def test_default_language(monkeypatch):
    """A new visitor reads English; the menu then offers Arabic, French and German."""
    monkeypatch.setattr(session, "DEFAULT_LANG", DEFAULT_LANG)
    app = visitor()
    assert app.session_state["lang"] == "en" and t("land_text", "en") in shown(app).replace("&#x27;", "'")
    assert list(LANGUAGES.values()) == ["en", "ar", "fr", "de"]


def test_login_brings_back_the_saved_language():
    person = member().person
    MemoryStore(user_database_path(person.id)).set_preferences({"lang": "ar"})
    app = visitor("views/login.py", lang="en")
    app.text_input(key="login_email").set_value("ada@example.com")
    app.text_input(key="login_password").set_value(PASSWORD)
    press(app, t("sign_in", "en"))
    app.run()
    assert app.session_state["lang"] == "ar" and app.selectbox(key="language_choice_ar").value == "العربية"
    app.selectbox(key="language_choice_ar").set_value("Deutsch").run()
    assert app.session_state["lang"] == "de"
    assert MemoryStore(user_database_path(person.id)).preferences()["lang"] == "de"
