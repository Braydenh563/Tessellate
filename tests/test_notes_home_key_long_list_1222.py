"""Home goes to the first note of a long list (hunt 2026-12-22).

Rows far from the window fold into runs of 50, and a move up into a run lands
on its last row. Home is a move up too, so from the end of a 1,200-note list it
stopped at note 50, 5,000 px down, and a second Home was needed.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _land(key: str, at: int) -> str:
    source = (JS_DIR / "notes-wire.js").read_text(encoding="utf-8")
    start = source.index("function initEntryListKeyboardNav() {")
    nav = source[start : source.index("\n}\n", start) + 3]
    script = """
const row = (name) => ({ name, focus() { landed = name; }, scrollIntoView() {} });
let landed = null, onKey = null;
//: Two folded runs of three around one built row.
const rows = [{ run: ["a", "b", "c"] }, row("d"), { run: ["e", "f", "g"] }];
const list = { addEventListener: (type, fn) => { if (type === "keydown") onKey = fn; } };
const $ = () => list, document = { addEventListener() {} };
const entryListItems = () => rows, entryListSetStop = () => {};
const noteWindow = { fill: (el, last = false) => (el.run ? row(el.run[last ? 2 : 0]) : el) };
"""
    script += nav + f"""
initEntryListKeyboardNav();
const target = {{ closest: (sel) => (sel === "li" ? rows[{at}] : null), matches: () => false }};
onKey({{ key: {json.dumps(key)}, target, preventDefault() {{}} }});
console.log(JSON.stringify(landed));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_home_lands_on_the_first_note():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _land("Home", 1) == "a"


def test_the_other_keys_land_where_they_did():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _land("End", 1) == "g"
    assert _land("ArrowUp", 1) == "c"
    assert _land("ArrowDown", 1) == "e"
