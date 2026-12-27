"""Source text: one Library writer per job (the count, the "nothing matched" block, the focus a chip keeps); that every tab calls it needs a browser to observe.

Library design pass, 2026-12-22. The count's own words run in node below.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import _js_scope

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
SURFACE = JS.parent / "surfaces" / "library.html"
TYPES = "\n".join((JS / name).read_text(encoding="utf-8") for name in ("library-doc-types.js", "library-contents-more.js"))


def _method(name: str) -> str:
    start = TYPES.index(f"nounCount.{name} = function")
    return TYPES[start : TYPES.index("\n};\n", start) + 4]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_heading_says_how_much_of_the_whole_is_showing():
    script = f"""
      const title = {{ textContent: "", style: {{ set minWidth(w) {{ widths.push(w); }} }}, append: (el) => (title.textContent += el.textContent) }}; const widths = []; const said = [];
      const group = {{}}; const bar = {{ querySelectorAll: (q) => (q.includes("search") ? [] : [group]) }}; title.closest = () => bar;
      const document = {{ documentElement: {{ dataset: {{}} }}, querySelector: () => title, createElement: () => ({{}}) }};
      const announce = (text) => said.push(text);
      const nounCount = (n, one, many = `${{one}}s`) => `${{n}} ${{n === 1 ? one : many}}`;
      {_method("dock")}
      const out = [[7, "document"], [0, "document"], [3, "document", undefined, 20], [0, "file", undefined, 12], [20, "file", undefined, 20]]
        .map((args) => (nounCount.dock("x", ...args), title.textContent));
      const idle = [["x", 0], ["x", 3], ["library", 0]].map(([dock, n]) => (nounCount.dock(dock, n, "file"), group.inert));
      console.log(JSON.stringify({{ out, said, idle, widths }}));
    """
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got["out"] == ["7 documents", "Documents", "3 of 20 documents", "0 of 12 files", "20 files"]
    assert got["idle"] == [True, False, False], "nothing to find dims the controls; All stays live for its Show binned"
    assert got["said"] == ["3 of 20 documents", "0 of 12 files"], "only a narrowed list is read out"
    #: The title keeps the same room whether or not a search narrows it, so the box beside it stays put (L-ui-modernisation-10650).
    assert got["widths"][2] == got["widths"][3] == got["widths"][4] == "7ch"


def test_every_tab_with_a_search_uses_the_one_no_match_block():
    callers = {
        "library-docs-images.js": "library-docs-search",
        "library.js": "library-images-search",
        "boards-gallery.js": "library-boards-search",
        "contacts.js": "contacts-search",
        "meetings-recordings.js": "recordings-search",
        "library-contents-more.js": "contents-filter",
    }
    for name, field in callers.items():
        text = (JS / name).read_text(encoding="utf-8")
        assert re.search(rf'nounCount\.noMatch\(.*"{field}"', text), name
    html = SURFACE.read_text(encoding="utf-8")
    for host in ("library-docs", "library-boards", "library-images", "contents"):
        assert f'<div id="{host}-no-match" class="empty-state hidden"></div>' in html, host
    clear = _method("noMatch")
    assert 'box.dispatchEvent(new Event("input"' in clear and "box.focus();" in clear


def test_a_rebuilt_chip_row_gives_the_focus_back():
    for name, box in (("library-doc-types.js", "library-filters"), ("boards-gallery.js", "library-boards-filter"), ("library-link-groups.js", "bookmark-group-chips")):
        text = _js_scope.unwrapped((JS / name).read_text(encoding="utf-8"))
        body = text[text.index(f'const box = $("{box}");') :]
        body = body[: body.index("\n}\n")]
        assert body.index("nounCount.keepChip(box)") < body.index("box.replaceChildren()") < body.rindex("refocus();"), name


def test_the_bin_and_the_activity_record_are_not_a_selection():
    html = SURFACE.read_text(encoding="utf-8")
    for bar in ("library-binbar", "library-activitybar"):
        assert f'<div id="{bar}" class="library-kindline muted hidden">' in html


def test_a_new_mark_is_shown():
    text = (JS / "meetings-recordings.js").read_text(encoding="utf-8")
    add = text[text.index("async function addRecordingMark(") :]
    assert "kit.recordingOpen(li);" in add[: add.index("\n  }\n")], "a new mark is shown"
