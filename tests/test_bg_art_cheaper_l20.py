"""L-ui-modernisation-20: aurora and microbes ask for 15 frames a second and
scale their per-frame motion by how many old frames a draw stands for, so
they look the same and draw half as often on a machine that runs 30.

Reads source text because the frame rate and per-frame scaling live in canvas scripts that need a browser animation loop; the text pins the constants a sweep measured.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import joined_file

FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _style(text: str, name: str) -> str:
    start = text.index(f"{name}(p, ctx) {{")
    return text[start : start + 9000]


def test_aurora_draws_at_fifteen_and_scales_its_motion():
    body = _style(Path(joined_file("bg-art.js")).read_text(), "aurora")
    assert re.search(r"\bfps: 15,", body)
    assert "const k = Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());" in body
    assert "t *= k;" in body  # the merged shape (test_bg_art_cheaper_three_l_ui_20.py)
    assert "(0.12 + z * 0.25) * k" in body


def test_microbes_draws_at_fifteen_and_steps_for_the_frames_it_skips():
    text = (FRONTEND / "bg-art-microbes.js").read_text()
    body = _style(text, "microbes") + text[text.index("settle()") :][:3000]
    assert re.search(r"\bfps: 15,", text)
    assert "owe += Math.min(30, bgArtFrameRate()) / Math.min(15, bgArtFrameRate());" in body  # the fraction carried, not rounded
    assert "bgArtFrameRate" in text.split("\n")[5]
