"""The words of a picture in the Library: found, and never claimed unsaved (hunt 2026-12-22).

The box over Images says "Search filenames, captions and text found in
images", and a picture whose text the vision model read ("ZEBRACROSS sign")
was not found by "zebracross": only the OCR engine's own reading was looked at.
And a description the server refused stayed on the card as if saved: the edit
put it on the row first and then put back the same row's text.

And no space could be typed in a description or in the text of a picture:
"Refused words" went in as "Refusedwords", because the paragraph that opens
its field on Space also claimed the field's own keys. Shift+Enter's new line too.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_search_reads_every_text_a_picture_has():
    source = frontend_text("library.js")
    start = source.index("  const matched = query\n")
    block = source[start : source.index("    : ofKind;", start) + 13]
    got = _node(
        """
const rows = [{ original_name: "Zebra.png" }, { caption: "a zebra" }, { ocr_text: "ZEBRA" }, { vision_ocr_text: "Zebra crossing" }, { caption: "a horse" }];
const find = (query, ofKind) => {"""
        + block
        + """ return matched.map((row) => rows.indexOf(row)); };
console.log(JSON.stringify([find("zebra", rows), find("", rows).length]));
"""
    )
    assert got == [[0, 1, 2, 3], 5]


@pytest.mark.parametrize(
    ("name", "head", "start_name"),
    [
        ("captionText", '    captionText.addEventListener("keydown"', "startEditingCaption"),
        ("ocrText", '    ocrText.addEventListener("keydown"', "startEditingOcr"),
        ("visionOcrText", '    visionOcrText.addEventListener("keydown"', "startEditingVisionOcr"),
    ],
)
def test_the_field_keeps_its_own_space(name, head, start_name):
    source = frontend_text("library.js")
    start = source.index(head)
    block = source[start : source.index("\n    });\n", start) + 9]
    got = _node(
        f"""
let opened = 0, stopped = 0, key;
const {start_name} = () => {{ opened += 1; }}, {name} = {{ addEventListener: (type, fn) => {{ key = fn; }} }};
{block}
const press = (target, k) => key({{ target, key: k, preventDefault: () => {{ stopped += 1; }} }});
press({{ tagName: "TEXTAREA" }}, " "); press({{ tagName: "TEXTAREA" }}, "Enter");
const inside = [opened, stopped];
press({name}, " ");
console.log(JSON.stringify([inside, opened, stopped]));
"""
    )
    assert got == [[0, 0], 1, 1]
