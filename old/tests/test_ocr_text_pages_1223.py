"""Source text: the selection's order and the page box are browser wiring; the page list is run in node.

The reading's pages and its selection (the owner, 2026-12-23: "hard or impossible to highlight multiple
lines", "select from a dropdown or type a number to jump to that page"). Dragging, copying and the page
box were driven in a browser with a three-page file; the page list is run here in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _js(name: str) -> str:
    return (FRONTEND / "js" / name).read_text(encoding="utf-8")


def _function(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n}\n", start) + 2]


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page list")
def test_the_page_list_names_every_page_of_a_short_file_and_stays_short_for_a_long_one() -> None:
    script = _function(_js("library-ocr-workspace.js"), "ocrPageChoices") + (
        "console.log(JSON.stringify([2, 50, 51, 237, 6000].map((n) => ocrPageChoices(n).map((row) => row.value))));"
    )
    lists = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert lists[0] == [1, 2]
    assert lists[1] == list(range(1, 51))
    for pages, listed in zip([51, 237, 6000], lists[2:], strict=True):
        assert listed[0] == 1 and listed[-1] == pages, "the first and the last page are always there"
        assert len(listed) <= 52
        assert listed == sorted(set(listed))


def test_a_selection_leaves_its_section_and_the_sections_are_typed_in_again_after() -> None:
    """Source text: a drag over two editable blocks needs a browser's own selection."""
    link = _js("library-ocr-link.js")
    wired = link[link.index("function wireAcross()") : link.index("function ocrWireLink()")]
    assert 'el.contentEditable = "false"' in link and 'el.contentEditable = "plaintext-only"' in link
    assert "chosen.isCollapsed" in wired and "closeSections()" in wired
    assert "selectAllSections()" in wired


def test_both_page_fields_turn_the_same_page() -> None:
    """Source text: what a turned page moves is measured in a browser."""
    surface = (FRONTEND / "surfaces" / "ocr.html").read_text(encoding="utf-8")
    assert surface.index('id="ocr-page-field"') < surface.index('id="ocr-text-page-field"') < surface.index('id="ocr-region-list"')
    fields = _function(_js("library-ocr-workspace.js"), "ocrSyncPageFields")
    assert fields.count("ocrLoadPage(") == 1 and fields.count("build(") == 2
