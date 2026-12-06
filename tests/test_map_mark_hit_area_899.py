"""Source text: the 24px hit area is a CSS rule on ::after that exists only in the stylesheet; no layout engine runs in pytest.

L-world-class-899: the task box (17px) and the note mark (16px) carry a 24px hit area on `::after`.
"""

import re
from pathlib import Path

LAZY = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    start = LAZY.index(selector + " {")
    return LAZY[start : LAZY.index("}", start)]


def test_task_and_note_marks_hold_a_24px_centred_hit_area_inside_the_gap_to_the_text():
    rule = _rule(".wb-map-task::after,\n.wb-map-note::after")
    assert "content: \"\"" in rule and "position: absolute" in rule
    # 4px past every side: 17px and 16px marks become 25px and 24px targets, reach under the 6px cap.
    assert "inset: -4px" in rule
    # The anchor: the button is the containing block, so the area follows the mark.
    assert "position: relative" in _rule(".wb-map-task")
    assert "position: relative" in _rule(".wb-map-note,\n.wb-map-audio")
    # Reach is 4px, under the 6px cap and under the 8px gap to the text.
    gap = re.search(r"--space-3: calc\((\d+(?:\.\d+)?)rem", (Path(__file__).resolve().parents[1] / "frontend/css/00-tokens-shell.css").read_text())
    assert float(gap.group(1)) * 16 >= 6 + 2
