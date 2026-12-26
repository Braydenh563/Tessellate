"""Source text: the render and the font stack are wiring no node stand-in reaches; the fit itself runs in node.

L-whiteboard-2507: a board text box never cuts its words, and the hand face is a bundled one.

A 134x36 box of 17px words drew 18 of the 26px its one line needs (the bottom of the "p" gone), and a box
whose text was made bigger in the Format panel kept its height (40px words: 62 of 180px). "Hand" named only
Windows and Apple faces, so anywhere else it fell to the browser's serif. The fit is run here in node on
stand-in elements; drawn and measured in the app by the sweep named in the CHANGELOG line.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ITEMS = frontend_text("whiteboard-items.js")


def _fn(name: str) -> str:
    start = ITEMS.index(f"function {name}(")
    return ITEMS[start : ITEMS.index("\n}\n", start) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_text_box_too_short_for_its_words_is_drawn_tall_enough() -> None:
    script = """
const el = (need, box) => ({ offsetHeight: box, need, style: {} });
const wbTextFitHeight = (e) => e.need;
const document = { fonts: { status: "loaded" } };
""" + _fn("wbFitTextBoxes") + """
const rows = [["text", {}, el(44, 36), 36], ["text", {}, el(60, 200), 200],
  ["text", { sticky: true }, el(400, 126), 126], ["text", { sticker: true }, el(90, 40), 40],
  ["image", {}, el(400, 80), 80]].map(([kind, data, node, height]) => ({ node, d: { kind, data, height } }));
wbFitTextBoxes({ each(f) { for (const r of rows) f.call(r.node, r.d); } });
console.log(JSON.stringify(rows.map((r) => [r.d.height, r.node.style.height || ""])));
"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [[44, "44px"], [200, ""], [126, ""], [40, ""], [80, ""]], "plain boxes grow; notes fold, nothing shrinks"


def test_the_render_fits_text_boxes_after_painting_them() -> None:
    assert "wbFitTextBoxes(objectUpdate)" in ITEMS


def test_the_hand_face_starts_with_a_bundled_one() -> None:
    stack = frontend_text("documents-wiring.js")
    assert "hand: '\"Patrick Hand\"," in stack
    css = (Path(__file__).resolve().parents[1] / "frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")
    assert re.search(r'font-family: "Patrick Hand";[^}]*url\("\.\./vendor/patrickhand/', css)
