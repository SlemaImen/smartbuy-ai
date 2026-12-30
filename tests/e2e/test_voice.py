"""Talking with the assistant. The browser does the listening; these tests cover what the app does with it."""

from types import SimpleNamespace

import pytest

from qavyn.config.translations import LANGUAGES, t
from qavyn.presentation.streamlit.components import voice
from tests.e2e.test_ui_pages import open_page, shown


def test_speakable_drops_what_is_only_visual():
    text = "## Résultat\n- **Pixel 9** à 799 € :material/check: ([voir](https://a.be/x))\nhttps://b.be"
    assert voice.speakable(text) == "Résultat\nPixel 9 à 799 € (voir)"


@pytest.mark.parametrize("said, expected", [("  un   casque ", "un casque"), (None, ""), (12, ""), ("a" * 900, "a" * voice.MAX_HEARD)])
def test_heard_text_is_cleaned(monkeypatch, said, expected):
    monkeypatch.setattr(voice, "st", SimpleNamespace(session_state={voice.KEY: {"heard": said}}))
    assert voice.heard() == expected


def test_every_label_exists_in_every_language():
    for lang in LANGUAGES.values():
        assert all(t(f"voice_{name}", lang) != f"voice_{name}" for name in voice.LABELS)


def test_spoken_question_gets_a_spoken_answer_and_a_typed_one_does_not():
    app = open_page("views/assistant.py", pending_prompt="smartphone max 900 euros", pending_voice=True)
    assert not app.exception and "product-img" in shown(app)
    assert app.session_state["chat_log"][-1]["aloud"]
    app.chat_input[0].set_value("smartphone max 800 euros").run()
    assert not app.exception and app.session_state["chat_log"][-1]["aloud"] is None
