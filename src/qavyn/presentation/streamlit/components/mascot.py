"""The QAVYN robot: one character, in several poses, drawn at every size through the stylesheet."""

import base64
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Literal

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FRONT = "<!-- front"

Pose = Literal["shop", "analyze", "compare", "recommend", "celebrate"]
# "shop" is the reference picture; the others are drawn on the shared body of assets/poses.
DRAWN: tuple[Pose, ...] = ("analyze", "compare", "recommend", "celebrate")


def pose_svg(pose: str) -> str:
    """The shared body with the arms and objects of one pose, behind it and in front of it."""
    behind, front = (ASSETS / "poses" / f"{pose}.svg").read_text(encoding="utf-8").split(FRONT)
    body = (ASSETS / "poses" / "body.svg").read_text(encoding="utf-8")
    return body.replace("\n  {behind}", f"\n{behind}").replace("\n  {front}", f"\n{FRONT}{front}")


def _url(kind: str, content: bytes) -> str:
    return f"url('data:image/{kind};base64,{base64.b64encode(content).decode()}')"


@lru_cache(maxsize=1)
def mascot_css() -> str:
    pictures = {
        ".robot-shop": _url("webp", (ASSETS / "robot.webp").read_bytes()),
        ".robot-face": _url("svg+xml", (ASSETS / "robot-face.svg").read_bytes()),
        **{f".robot-{pose}": _url("svg+xml", pose_svg(pose).encode()) for pose in DRAWN},
    }
    return "<style>" + "".join(f"{name} {{ background-image: {url}; }}" for name, url in pictures.items()) + "</style>"


def avatar() -> str:
    """Picture beside the assistant's messages."""
    return str(ASSETS / "robot-face.svg")


def robot_html(size: str = "medium", label: str = "", pose: Pose = "shop") -> str:
    """The whole robot: large, medium, small or tiny. Decorative unless a label is given."""
    role = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true"'
    return f'<div class="robot robot-{size} robot-{pose}" {role}></div>'


FACE = '<span class="robot-face" aria-hidden="true"></span>'
