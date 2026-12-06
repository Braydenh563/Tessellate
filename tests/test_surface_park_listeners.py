"""A parked surface takes its listeners off, and its next build puts the same ones back (L-general-152).

Measured in headless Chromium (scratchpad probe `grow.js`, CDP `Performance.getMetrics` and
`DOMDebugger.getEventListeners`): parked nodes kept their wiring, so after closing everything and
70 s the page still held the board's and the documents tab's listeners. This runs the recording in
Node against `EventTarget` stand-ins: element listeners, a window listener a board file adds once
the board is built, and the ones that must not come back (removed, aborted, `once`).
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BODY = ROOT / "frontend/js/settings-body.js"

SCRIPT = r"""
const vm = require("vm");
globalThis.window = new EventTarget();
const doc = new EventTarget();
doc.querySelectorAll = () => [];
doc.getElementById = () => null;
globalThis.document = doc;
vm.runInThisContext(require("fs").readFileSync(process.argv[1], "utf8"), { filename: "/js/settings-body.js" });
class El extends EventTarget { constructor() { super(); this.nodeType = 1; } }
const out = {};
const el = new El();
const root = { querySelectorAll: () => [el] };
let hits = 0, onceHits = 0, gone = 0, aborted = 0;
const hit = () => hits++;
el.addEventListener("x", hit);
el.addEventListener("x", () => onceHits++, { once: true });
const dropped = () => gone++;
el.addEventListener("y", dropped);
const ctl = new AbortController();
el.addEventListener("z", () => aborted++, { signal: ctl.signal });
SURFACES.set("t", { done: true, after: [] });
SURFACES.listen(root, "t", "removeEventListener");
el.dispatchEvent(new Event("x"));
out.parkedHits = hits;
el.removeEventListener("y", dropped);
ctl.abort();
SURFACES.listen(root, "t", "addEventListener");
el.dispatchEvent(new Event("x")); el.dispatchEvent(new Event("x"));
el.dispatchEvent(new Event("y")); el.dispatchEvent(new Event("z"));
Object.assign(out, { hits, onceHits, gone, aborted });
SURFACES.set("board", { done: true, after: [] });
let boardHits = 0;
globalThis.boardHit = () => boardHits++;
vm.runInThisContext('window.addEventListener("w", boardHit)', { filename: "/js/whiteboard-probe.js" });
let coreHits = 0;
window.addEventListener("w", () => coreHits++);
SURFACES.listen({ querySelectorAll: () => [] }, "board", "removeEventListener");
window.dispatchEvent(new Event("w"));
out.boardParked = boardHits;
SURFACES.listen({ querySelectorAll: () => [] }, "board", "addEventListener");
window.dispatchEvent(new Event("w"));
Object.assign(out, { boardHits, coreHits });
console.log(JSON.stringify(out));
process.exit(0);
"""


@pytest.fixture(scope="module")
def result():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [node, "-e", SCRIPT, str(BODY)], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr[-2000:]
    import json

    return json.loads(done.stdout.strip().splitlines()[-1])


def test_a_parked_element_hears_nothing_and_the_build_wires_it_again(result):
    assert result["parkedHits"] == 0
    assert result["hits"] == 2


def test_a_removed_an_aborted_or_a_once_listener_is_not_put_back(result):
    assert result["gone"] == 0
    assert result["aborted"] == 0
    assert result["onceHits"] == 1


def test_a_board_files_window_listener_goes_with_the_board_and_the_core_ones_stay(result):
    assert result["boardParked"] == 0
    assert result["boardHits"] == 1
    assert result["coreHits"] == 2


def test_a_bundle_names_the_line_each_of_its_files_starts_on():
    import json

    from tessellate.api.routes_bundle import _bundle

    names = ("whiteboard-render.js", "documents-instruments.js")
    body = _bundle(names)[0].decode()
    head, _, tail = body.rpartition("\n;(window.bundleLines ||= new Map()).set(document.currentScript?.src, ")
    starts = json.loads(tail.rsplit(");", 1)[0])
    lines = head.split("\n")
    assert [name for _, name in starts] == list(names)
    assert lines[starts[1][0] - 2] == ";"
    assert starts[0][0] == 1
