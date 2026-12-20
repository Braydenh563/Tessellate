"""A picture's width and alignment written back into its markdown
(DOCUMENTS_PLAN decision 8, the audit's D5): `imageAltWith`, in the pure
`IMAGE-LAYOUT` region of image-layout.js, run in node. The grip and the align menu
in Live call it; `scratchpad/ui-sweeps/mmd2-1005-imagegrip.js` drives them.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from tests.test_doc_columns import blocks_source


CASES = [
    # (alt, change, wanted)
    ["A river", {"width": 300}, "A river|300"],
    ["A river|400|center", {"width": 250}, "A river|250|center"],
    ["A river|400|center", {"align": "right"}, "A river|400|right"],
    ["A river|400|center", {"align": None}, "A river|400"],
    ["A river|400|center", {"width": None}, "A river|center"],
    ["Photo|300x200|left|taken at dawn", {"width": 320}, "Photo|320|left|taken at dawn"],
    ["", {"width": 120}, "|120"],
    ["Plain", {"align": "center"}, "Plain|center"],
    # wrap (text runs beside a left or right picture) rides after the alignment
    ["A river|300|left", {"wrap": True}, "A river|300|left|wrap"],
    ["A river|300|left|wrap", {"align": "center", "wrap": None}, "A river|300|center"],
    ["A river|wrap|taken at dawn", {"width": 200}, "A river|200|wrap|taken at dawn"],
]


def test_an_images_options_are_rewritten_in_place():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    body = blocks_source() + "\nconst cases = " + json.dumps(CASES) + ";\n" + (
        "console.log(JSON.stringify(cases.map(([alt, change]) => imageAltWith(alt, change))));"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(body)
    try:
        out = subprocess.run([node, handle.name], capture_output=True, text=True, timeout=30, check=True)
    finally:
        Path(handle.name).unlink(missing_ok=True)
    got = json.loads(out.stdout)
    assert got == [want for _, _, want in CASES]


def _node(expression: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    body = blocks_source() + "\nconsole.log(JSON.stringify(" + expression + "));"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(body)
    try:
        out = subprocess.run([node, handle.name], capture_output=True, text=True, timeout=30, check=True)
    finally:
        Path(handle.name).unlink(missing_ok=True)
    return json.loads(out.stdout)


def test_wrap_is_an_option_not_a_caption():
    got = _node('[imageOptions("A river|300|right|wrap"), imageOptions("A river|wrapped")]')
    assert got[0] == {"name": "A river", "width": 300, "align": "right", "wrap": True, "caption": ""}
    assert got[1]["wrap"] is False and got[1]["caption"] == "wrapped"


def _apply(text: str, plan: dict) -> tuple[str, int]:
    change = plan["change"]
    if change:
        text = text[: change["from"]] + change["insert"] + text[change["to"] :]
    return text, plan["caret"]


PIC = "![A](/u.png)"


@pytest.mark.parametrize(
    ("text", "dir", "after", "caret_line"),
    [
        # a blank line already there takes the caret, nothing is written
        (f"Before\n\n{PIC}\n\nAfter", -1, f"Before\n\n{PIC}\n\nAfter", 1),
        (f"Before\n\n{PIC}\n\nAfter", 1, f"Before\n\n{PIC}\n\nAfter", 3),
        # first and last in the document: an empty line is made
        (f"{PIC}\n\nAfter", -1, f"\n{PIC}\n\nAfter", 0),
        (f"Before\n\n{PIC}", 1, f"Before\n\n{PIC}\n", 3),
        (PIC, 1, f"{PIC}\n", 1),
        (PIC, -1, f"\n{PIC}", 0),
        # flush against other text: an empty line is made between
        (f"Before\n{PIC}\nAfter", -1, f"Before\n\n{PIC}\nAfter", 1),
        (f"Before\n{PIC}\nAfter", 1, f"Before\n{PIC}\n\nAfter", 2),
        # sharing its line with a sentence
        (f"Text {PIC} more", -1, f"Text \n\n{PIC} more", 1),
        (f"Text {PIC} more", 1, f"Text {PIC}\n\n more", 1),
        # a blank line that is the document's last
        (f"{PIC}\n", 1, f"{PIC}\n", 1),
    ],
)
def test_the_caret_goes_to_a_line_above_or_below_a_picture(text, dir, after, caret_line):
    at = text.index(PIC)
    plan = _node(f"imageCaretPlan({json.dumps(text)}, {at}, {at + len(PIC)}, {dir})")
    written, caret = _apply(text, plan)
    assert written == after
    line = written[:caret].count("\n")
    assert line == caret_line
    start = written.rfind("\n", 0, caret) + 1
    end = written.find("\n", caret)
    assert written[start : end if end >= 0 else len(written)] == "", "the caret is on an empty line"


@pytest.mark.parametrize(
    ("text", "after"),
    [
        (f"Before\n\n{PIC}\n\nAfter", "Before\n\nAfter"),
        (f"{PIC}\n\nAfter", "After"),
        (f"Before\n\n{PIC}", "Before\n"),
        (f"Before\n{PIC}\nAfter", "Before\nAfter"),
        (PIC, ""),
        (f"A sentence {PIC} goes on", "A sentence  goes on"),
    ],
)
def test_deleting_a_picture_takes_its_line_and_one_blank_line(text, after):
    at = text.index(PIC)
    cut = _node(f"imageDeletePlan({json.dumps(text)}, {at}, {at + len(PIC)})")
    assert text[: cut["from"]] + text[cut["to"] :] == after
