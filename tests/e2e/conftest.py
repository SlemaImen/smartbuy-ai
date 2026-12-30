"""The interface tests run signed in, with the default test database as the person's own."""

import pytest

from qavyn.infrastructure.persistence.sqlite.database import database_path
from qavyn.presentation.streamlit import session


@pytest.fixture(autouse=True)
def one_database(monkeypatch):
    """Lets a test prepare and inspect the person's data with a plain MemoryStore()."""
    monkeypatch.setattr(session, "user_database_path", lambda user_id: database_path())
