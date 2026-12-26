"""Source text: the code under test is a classic browser script, so this reads its text and runs it in Node (no browser here) against stand-in targets. A parked surface takes its page-wide listeners off, and its next build puts the same ones back (L-general-152).

A window or document listener a surface's files add through `SURFACES.on` keeps running while the
surface is parked unless it is taken off (the board's capture-phase `pointermove` ran on every move
anywhere in the app). Element listeners are left on: a parked node gets no events, and unwiring them
through a page-wide `EventTarget.prototype` patch measured no heap saving (headless Chromium, CDP
`Performance.getMetrics` after a forced GC, board and documents opened then parked: 13.51 MB with the
patch, 13.27 MB without) while every window or document listener paid 18 to 22 microseconds for a
stack trace (0.5 native). This runs `SURFACES.on` in Node against `EventTarget` stand-ins.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend/js"
BODY = JS / "settings-body.js"

SCRIPT = r"""
const vm = require("vm");
globalThis.window = new EventTarget();
const nativeAdd = EventTarget.prototype.addEventListener;
const doc = new EventTarget();
doc.querySelectorAll = () => [];
doc.getElementById = (id) => (id === "board" ? host : null);
doc.createDocumentFragment = () => ({ append() {} });
doc.createElement = () => ({});
globalThis.document = doc;
const host = { isConnected: true, childNodes: [], append() {}, getClientRects: () => [] };
vm.runInThisContext(require("fs").readFileSync(process.argv[1], "utf8"), { filename: "/js/settings-body.js" });
const out = {};
let boardHits = 0, coreHits = 0, laterHits = 0;
SURFACES.set("board", { done: true, after: [], host });
SURFACES.on("board", window, "w", () => boardHits++);
window.addEventListener("w", () => coreHits++);
SURFACES.park("board");
out.parked = SURFACES.get("board").parked && !SURFACES.get("board").done;
window.dispatchEvent(new Event("w"));
out.boardWhileParked = boardHits;
SURFACES.on("board", window, "w", () => laterHits++);
window.dispatchEvent(new Event("w"));
out.laterWhileParked = laterHits;
const entry = SURFACES.get("board");
entry.tpl = { parentNode: host, replaceWith() {} };
entry.frag = {};
surfaceBuild("board");
window.dispatchEvent(new Event("w"));
Object.assign(out, { boardHits, coreHits, laterHits, rebuilt: entry.done });
let looseHits = 0;
SURFACES.on("nowhere", window, "w", () => looseHits++);
window.dispatchEvent(new Event("w"));
Object.assign(out, { looseHits, coreAfter: coreHits });
out.prototypeUntouched = EventTarget.prototype.addEventListener === nativeAdd;
console.log(JSON.stringify(out));
process.exit(0);
"""


@pytest.fixture(scope="module")
def result():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", SCRIPT, str(BODY)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_a_surfaces_window_listener_is_off_while_parked_and_back_after_the_build(result):
    assert result["parked"] is True
    assert result["boardWhileParked"] == 0
    assert result["rebuilt"] is True
    assert result["boardHits"] == 1


def test_one_added_while_parked_waits_for_the_build(result):
    assert result["laterWhileParked"] == 0
    assert result["laterHits"] == 1


def test_the_core_ones_stay_and_a_surface_never_built_still_hears(result):
    assert result["coreHits"] == 3
    assert result["coreAfter"] == 4
    assert result["looseHits"] == 1


def test_no_page_wide_listener_patch():
    """Replace, do not layer: the prototype patch and the bundle line map it read are gone."""
    for path in sorted(JS.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        assert "EventTarget.prototype.addEventListener =" not in text, path.name
        assert "proto.addEventListener = function" not in text, path.name
        assert "bundleLines" not in text, path.name
    assert "bundleLines" not in (ROOT / "src/tessellate/api/routes_bundle.py").read_text(encoding="utf-8")


def test_the_prototype_is_native_after_boot(result):
    assert result["prototypeUntouched"] is True


def test_the_board_and_documents_route_their_page_wide_listeners_through_on():
    assert 'SURFACES.on("board", document, "pointermove", wbFormatLiveSoon, true);' in (JS / "whiteboard-format.js").read_text()
    assert 'SURFACES.on("documents", window, "keydown", (event) => {' in (JS / "documents-ide.js").read_text()
    assert 'SURFACES.on("documents", document, "doc-shown",' in (JS / "documents-subpages.js").read_text()
