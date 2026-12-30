"""The route that sets the login cookie."""

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from qavyn.application.services.auth_service import AuthService
from qavyn.presentation.streamlit import server
from qavyn.presentation.streamlit.session import COOKIE, COOKIE_ROUTE

PASSWORD = "Correct-horse-9"


@pytest.fixture
def browser():
    return TestClient(Starlette(routes=server.app._user_routes))


def ticket(remember):
    auth = AuthService()
    if not auth.store.user_by_email("ada@example.com"):
        auth.register("Ada", "ada@example.com", PASSWORD, PASSWORD, True)
    return auth.login("ada@example.com", PASSWORD, remember)[1]


def test_cookie_is_hidden_from_scripts_and_given_once(browser):
    given = ticket(True)
    answer = browser.post(COOKIE_ROUTE, headers={"X-Qavyn-Ticket": given, "X-Forwarded-Proto": "https"})
    header = answer.headers["set-cookie"].lower()
    assert answer.status_code == 204 and all(word in header for word in ("httponly", "samesite=lax", "secure", "max-age"))
    assert browser.post(COOKIE_ROUTE, headers={"X-Qavyn-Ticket": given}).status_code == 403


def test_without_remember_the_cookie_ends_with_the_browser(browser):
    answer = browser.post(COOKIE_ROUTE, headers={"X-Qavyn-Ticket": ticket(False)})
    assert "max-age" not in answer.headers["set-cookie"].lower() and AuthService().restore(answer.cookies[COOKIE])


def test_other_sites_cannot_use_the_route(browser):
    # A form or link of another site cannot add the header, and no permission to add it is ever given.
    assert browser.post(COOKIE_ROUTE).status_code == 403 == browser.delete(COOKIE_ROUTE).status_code
    asked = browser.options(COOKIE_ROUTE, headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in asked.headers
