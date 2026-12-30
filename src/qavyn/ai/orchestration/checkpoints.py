"""Progress saved after each step, so a turn can wait for an answer or survive a restart."""

from contextlib import contextmanager
from typing import Iterator

from langgraph.checkpoint.sqlite import SqliteSaver

from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore


@contextmanager
def open_checkpoints(store: MemoryStore | None, save_progress: bool = True) -> Iterator[SqliteSaver | None]:
    """The saver of a store, or None when nothing is saved."""
    if store is None or not save_progress:
        yield None
        return
    # Closed after each run: an open file could not be moved or deleted on Windows.
    with SqliteSaver.from_conn_string(str(store.checkpoint_path)) as saver:
        yield saver
