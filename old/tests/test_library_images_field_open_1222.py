"""A redraw of the pictures waits for the field you are typing in (hunt 2026-12-22).

The gallery rebuilds every tile. Only the poll looked for an open field, and
only before it asked the server: an upload that finished while a picture was
being renamed took the field away and saved "half typed na" as its name.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(steps: str):
    source = (JS_DIR / "library.js").read_text(encoding="utf-8")
    start = source.index("async function renderLibraryImagesGallery(")
    body = source[start : source.index("\n}\n", start) + 3]
    at = source.find("renderLibraryImagesGallery.kept = ")
    if at >= 0:
        body += source[at : source.index("\n};\n", source.index("renderLibraryImagesGallery.waits = ")) + 4]
    script = """
const field = { isConnected: false }, seen = [];
const grid = { querySelector: (sel) => (sel.includes("ocr-input") && sel.includes("rename-input") && sel.includes("caption-input") && field.isConnected ? field : null), replaceChildren() {} };
const $ = (id) => (id === "library-images-grid" ? grid : { classList: { add() {}, remove() {} } });
let libraryImagesGen = 0, libraryImagesLoaded = false, libraryImagesSignature = "", libraryImagesCache = [];
const MEDIA_PAGE_SIZE = 9, applyLibraryMediaView = () => {}, showSkeletons = () => seen.push("skeletons"), clearSkeletons = () => {}, isImageUrl = () => true;
const surfaceFailed = () => {}, surfaceRecovered = () => {}, libraryImagesFingerprint = (rows) => JSON.stringify(rows);
const filterLibraryImagesGallery = () => seen.push(libraryImagesCache.map((row) => row.id).join());
let rows = [{ id: 1 }], late = null;
const apiPagedList = async (path) => { if (path !== "/media") return []; await late?.(); return rows; };
const timers = [];
const setTimeout = (fn) => timers.push(fn), clearTimeout = () => { timers.length = 0; };
const tick = async () => { for (const fn of timers.splice(0)) fn(); for (let i = 0; i < 30; i++) await null; };
"""
    script += body + "(async () => {" + steps + "\nconsole.log(JSON.stringify(seen)); })();"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_with_no_field_open_it_draws_at_once():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("await renderLibraryImagesGallery();") == ["skeletons", "1"]


def test_an_open_field_holds_the_redraw_until_it_closes():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("""
field.isConnected = true; await renderLibraryImagesGallery(); await tick(); await tick(); seen.push("typed on");
field.isConnected = false; await tick();
""") == ["typed on", "skeletons", "1"]


def test_a_field_opened_while_the_list_is_out_holds_it_too():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("""
late = () => { field.isConnected = true; late = null; };
await renderLibraryImagesGallery({ ifUnchanged: "skip" }); seen.push("typed on");
field.isConnected = false; await tick();
""") == ["typed on", "1"]
