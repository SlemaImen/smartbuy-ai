import pytest

from tools import llm_client


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """Keep tests off the network and away from the user's real database."""

    class NoClient:
        @property
        def beta(self):
            raise llm_client.LLMUnavailable("no_credentials")

    monkeypatch.setattr(llm_client, "get_client", NoClient)
    monkeypatch.setenv("SMARTBUY_DB", str(tmp_path / "test.db"))
