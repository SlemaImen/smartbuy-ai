"""Public demo: one temporary space per visitor, few searches, no real purchase, no paid model.

Turned on with SHOPILOT_DEMO=1. Without it, nothing here has any effect.
"""

import json
import logging
import os
import tempfile
import threading
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
VISITOR_LIMIT, DAILY_LIMIT = 5, 20
KEPT_HOURS = 48
CACHE_SECONDS, CACHE_SIZE = 3600, 200

_visitor: ContextVar[str] = ContextVar("demo_visitor", default="unknown")
_lock = threading.Lock()
_used: dict[str, int] = {}
_searches: dict[str, tuple[float, dict[str, Any]]] = {}


def enabled() -> bool:
    return os.getenv("SHOPILOT_DEMO", "").strip().lower() in {"1", "true", "yes", "on"}


def _limit(name: str, default: int) -> int:
    try:
        return max(int(os.getenv(name) or default), 0)
    except ValueError:
        logger.error("%s must be a whole number; %d is used.", name, default)
        return default


def visitor_limit() -> int:
    return _limit("SHOPILOT_DEMO_VISITOR_LIMIT", VISITOR_LIMIT)


def folder() -> Path:
    return Path(os.getenv("SHOPILOT_DEMO_DIR") or Path(tempfile.gettempdir()) / "shopilot-demo")


# ── Visitors ────────────────────────────────────────────────────────────

def new_visitor() -> Path:
    """Database of a new visitor. Those of visitors gone for long are deleted."""
    home = folder()
    home.mkdir(parents=True, exist_ok=True)
    for old in home.glob("visitor-*.db"):
        try:
            if time.time() - old.stat().st_mtime > KEPT_HOURS * 3600:
                old.unlink()
        except OSError:
            pass  # in use, or already deleted by another visit
    return home / f"visitor-{uuid.uuid4().hex}.db"


def enter(visitor: str) -> None:
    """Requests made from here on count for this visitor."""
    _visitor.set(visitor)


# ── Paid searches ───────────────────────────────────────────────────────

def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _used_today() -> int:
    try:
        saved = json.loads((folder() / "usage.json").read_text("utf-8"))
        return int(saved["count"]) if saved["day"] == _today() else 0
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def take_request() -> bool:
    """Count one paid request. False when the visitor or the day has none left."""
    visitor = _visitor.get()
    with _lock:
        today = _used_today()
        if _used.get(visitor, 0) >= visitor_limit() or today >= _limit("SHOPILOT_DEMO_DAILY_LIMIT", DAILY_LIMIT):
            return False
        folder().mkdir(parents=True, exist_ok=True)
        (folder() / "usage.json").write_text(json.dumps({"day": _today(), "count": today + 1}), "utf-8")
        _used[visitor] = _used.get(visitor, 0) + 1
        return True


def cached_search(key: str) -> tuple[float, dict[str, Any]] | None:
    """The same search made less than an hour ago, by anyone, and when it was made."""
    with _lock:
        found = _searches.get(key)
        return found if found and time.time() - found[0] < CACHE_SECONDS else None


def keep_search(key: str, payload: dict[str, Any]) -> None:
    with _lock:
        _searches.pop(key, None)
        while len(_searches) >= CACHE_SIZE:
            _searches.pop(next(iter(_searches)))
        _searches[key] = (time.time(), payload)
