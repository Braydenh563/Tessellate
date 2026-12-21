"""Source text: the wiring (props row, Read, HTML export, Word) has no browser here; the pure reader runs in node.

L-documents-1556: document-wide heading styles (`heading-font`, `heading-size`, `heading-color` in the front matter).

Measured in the app: h1 26.5px to 31.8px, colour rgb(138, 59, 18), Georgia."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
COLUMNS_JS = JS / "documents-columns.js"


def _region() -> str:
    text = unwrapped(COLUMNS_JS.read_text(encoding="utf-8"))
    return text.split("// DOC-BLOCKS-BEGIN", 1)[1].split("// DOC-BLOCKS-END", 1)[0]


def _style(entries: list[tuple[str, str]]) -> dict:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    data = json.dumps([{"key": k, "value": {"text": v}} for k, v in entries])
    script = _region() + f"\nconsole.log(JSON.stringify(docHeadingStyleOf({data})));"
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_the_three_keys_are_read_and_nothing_else_is_believed() -> None:
    assert _style([("heading-font", "Serif"), ("heading-size", "large"), ("heading-color", "#8A3B12")]) == {
        "font": "serif", "size": "large", "color": "#8a3b12"}
    assert _style([("heading-font", "comic"), ("heading-size", "huge"), ("heading-color", "red")]) == {"font": "", "size": "", "color": ""}
    assert _style([]) == {"font": "", "size": "", "color": ""}
    assert _style([("heading-color", "#abc")])["color"] == "#abc"


def test_every_surface_reads_the_one_setting() -> None:
    props = (JS / "documents-props.js").read_text(encoding="utf-8")
    assert "docColumnsField.headingsRow" in props and 'startsWith("heading-")' in props
    assert "docColumnsField.headings(preview, fm)" in (JS / "documents-preview.js").read_text(encoding="utf-8")
    assert "docColumnsField.headings.css(docText())" in (JS / "documents-export.js").read_text(encoding="utf-8")
    assert "docColumnsField.headings.word(text" in (JS / "documents-word.js").read_text(encoding="utf-8")
