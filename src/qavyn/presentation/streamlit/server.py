"""Recommended way to start QAVYN: the Streamlit app plus the route that sets the login cookie.

streamlit run src/qavyn/presentation/streamlit/server.py

`streamlit run .../app.py` works too, but then reloading the page asks to log in again.
"""

import importlib
import os
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

# Lets `streamlit run` find the qavyn package when it is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import streamlit as st
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from qavyn.application.services.auth_service import AuthService
from qavyn.presentation.streamlit.session import COOKIE, COOKIE_ROUTE

os.environ["QAVYN_COOKIES"] = "1"


async def cookie(request: Request) -> Response:
    # Another site cannot send this header without a permission this server never gives.
    ticket = request.headers.get("x-qavyn-ticket")
    if ticket is None:
        return Response(status_code=403)
    secure = "https" in (request.url.scheme, request.headers.get("x-forwarded-proto"))
    options = {"path": "/", "httponly": True, "samesite": "lax", "secure": secure}
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    if request.method == "DELETE":
        response.delete_cookie(COOKIE, **options)
        return response
    redeemed = await run_in_threadpool(lambda: AuthService().redeem(ticket))
    if redeemed is None:
        return Response(status_code=403)
    token, lifetime = redeemed
    response.set_cookie(COOKIE, token, max_age=lifetime, **options)
    return response


@asynccontextmanager
async def warm_up(_app):
    """Load the libraries of the agents while the first visitor reads the home page: they take over ten seconds."""
    threading.Thread(target=importlib.import_module, args=("qavyn.application.workflows.shopping_workflow",), daemon=True).start()
    yield


app = st.App("app.py", lifespan=warm_up, routes=[Route(COOKIE_ROUTE, cookie, methods=["POST", "DELETE"])])
