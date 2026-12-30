"""Talking with the agent: the browser turns speech into text and reads the replies aloud."""

import re
from collections.abc import Callable
from pathlib import Path

import streamlit as st

from qavyn.config.translations import t

ASSETS = Path(__file__).resolve().parents[1] / "assets"
KEY = "voice"
MAX_HEARD = 500
LABELS = (
    "speak", "finish", "cancel", "listen", "stop", "listening", "nothing_heard",
    "blocked", "no_microphone", "unsupported", "failed", "no_voice",
)
HTML = """
<div class="voice">
  <button type="button" class="mic"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg><span></span></button>
  <button type="button" class="cancel" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg><span></span></button>
  <button type="button" class="listen" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10v4h4l5 4V6L8 10zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/></svg><span></span></button>
  <p class="status" role="status"></p>
</div>
"""


def speakable(text: str) -> str:
    """The reply without what only makes sense on screen: Markdown signs, icons and addresses."""
    text = re.sub(r":material/\w+:", "", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}|[-*+>])\s+", "", text)
    text = re.sub(r"[*`|\\]|__", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def heard() -> str:
    """What was just said, for the callback of the bar."""
    said = st.session_state[KEY].get("heard")
    return " ".join(said.split())[:MAX_HEARD] if isinstance(said, str) else ""


def voice_bar(lang: str, reply: str, auto: str | None, busy: bool, on_heard: Callable[[], None]) -> None:
    """Microphone and "listen" button. `auto` names a reply to read without being asked, once."""
    # Registered at each run, like the page itself: the registry belongs to the running server.
    bar = st.components.v2.component(
        "qavyn_voice", html=HTML,
        css=(ASSETS / "voice.css").read_text(encoding="utf-8"), js=(ASSETS / "voice.js").read_text(encoding="utf-8"),
    )
    bar(
        key=KEY, on_heard_change=on_heard,
        data={
            "lang": lang, "text": speakable(reply), "auto": auto, "busy": busy,
            "labels": {name: t(f"voice_{name}", lang) for name in LABELS},
        },
    )
