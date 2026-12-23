"""Back and Forward step over a document, chat or note binned since it was visited (L-documents-3252):
they used to show "That document is not here" and stay. `navHistorySkip` runs in node, the walker stubbed."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SRC = (JS_DIR / "nav-history.js").read_text(encoding="utf-8")
SKIP = SRC[SRC.index("  function navHistorySkip"):]
SKIP = SKIP[: SKIP.index("\n  }\n") + 4]


def skip(sections, gone, at):
    stack = [{"tab": "documents", "section": s} for s in sections]
    script = f"""
const tabHistory = {{ stack: {json.dumps(stack)}, index: {gone} }};
const paintTabHistory = () => {{}};
let asked;
const goToTabHistory = (i) => (asked = i);
{SKIP}
navHistorySkip({gone}, {at});
console.log(JSON.stringify([tabHistory.stack.map((e) => e.section), tabHistory.index, asked]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_back_drops_the_binned_entry_and_goes_on():
    assert skip(["doc:1", "doc:2", "doc:3"], 1, 2) == [["doc:1", "doc:3"], 1, 0]


def test_back_passes_the_place_already_on_screen():
    assert skip(["doc:9", "doc:1", "doc:2", "doc:1"], 2, 3) == [["doc:9", "doc:1"], 1, 0]


def test_forward_drops_it_too():
    assert skip(["doc:1", "doc:2", "doc:3"], 1, 0) == [["doc:1", "doc:3"], 0, 1]
