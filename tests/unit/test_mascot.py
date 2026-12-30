"""The robot keeps one body, whatever it is doing."""

from xml.etree import ElementTree

import pytest

from qavyn.presentation.streamlit.components.mascot import DRAWN, mascot_css, pose_svg, robot_html


@pytest.mark.parametrize("pose", DRAWN)
def test_pose_is_a_valid_drawing_on_the_shared_body(pose):
    svg = pose_svg(pose)
    ElementTree.fromstring(svg)
    assert "{" + "behind}" not in svg.split("-->", 1)[1] and "{front}" not in svg.split("-->", 1)[1]
    assert svg.count('id="shell"') == 1 and svg.count("<!-- head -->") == 1


def test_every_pose_has_a_picture():
    for pose in ("shop", *DRAWN):
        assert f".robot-{pose} {{" in mascot_css() and f"robot-{pose}" in robot_html(pose=pose)
