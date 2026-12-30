import pytest
import streamlit as st

from qavyn.infrastructure.external.llm import llm_client
from qavyn.presentation.streamlit import session


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """Keep tests off the network and away from the user's real database."""

    class NoClient:
        @property
        def beta(self):
            raise llm_client.LLMUnavailable("no_credentials")

    monkeypatch.setattr(llm_client, "get_client", NoClient)
    monkeypatch.setenv("SMARTBUY_DB", str(tmp_path / "test.db"))
    # The interface tests read the French texts; test_default_language checks the real default.
    monkeypatch.setattr(session, "DEFAULT_LANG", "fr")
    # Streamlit's test client answers with a mock object where a browser without cookies sends nothing.
    monkeypatch.setattr(type(st.context), "cookies", property(lambda self: {}))
