"""Source text: the bulk sheet needs a page to be built, so its deciding lines are read; the gallery runs in node.

A refresh that fails once keeps the gallery, and refused bulk tags stay in their sheet (bug hunt 2026-12-22).

Images and Files are two lists. Either one failing (the six-second look included) counted as an empty list, so the page
showed nothing with nothing said. And the bulk tag sheet closed on a refused save, with the typed tags in it."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

HARNESS = """
let libraryImagesGen = 0, libraryImagesCache = [], libraryImagesLoaded = false, libraryImagesSignature = "";
let down = "";
const said = [];
const MEDIA_PAGE_SIZE = 200;
const el = { classList: { add() {}, remove() {}, toggle() {} }, querySelector: () => null, replaceChildren() {} };
const $ = () => el;
const applyLibraryMediaView = () => {}, showSkeletons = () => {}, clearSkeletons = () => {}, filterLibraryImagesGallery = () => {};
const surfaceFailed = () => said.push("failed"), surfaceRecovered = () => {}, isImageUrl = () => true;
const toast = (text) => said.push(text);
const libraryImagesFingerprint = (rows) => rows.length;
const rows = { "/media": [{ id: 1 }, { id: 2 }], "/files/gallery": [{ id: 3, mime: "application/pdf" }] };
const apiPagedList = async (url) => { if (down.includes(url)) throw new Error("500"); return rows[url].map((r) => ({ ...r })); };
FUNCTION
renderLibraryImagesGallery.waits = () => false;
(async () => {
  const out = {};
  const look = async (failing, options) => { down = failing; await renderLibraryImagesGallery(options); return libraryImagesCache.length; };
  out.first = await look("/files/gallery");
  out.loaded = libraryImagesLoaded;
  out.said = said.splice(0);
  out.whole = await look("");
  out.pictures = await look("/media", { ifUnchanged: "skip" });
  out.files = await look("/files/gallery", { ifUnchanged: "skip" });
  out.both = await look("/media /files/gallery");
  out.quiet = said;
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_failed_look_keeps_the_rows_and_a_failed_first_one_says_so():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    source = frontend_text("library.js")
    start = source.index("async function renderLibraryImagesGallery(")
    shipped = source[start : source.index("\nrenderLibraryImagesGallery.waits", start) + 1]
    ran = subprocess.run(
        ["node", "-e", HARNESS.replace("FUNCTION", shipped)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert ran.returncode == 0, ran.stderr
    out = json.loads(ran.stdout)
    assert out["first"] == 2 and not out["loaded"], "half a list is not the whole gallery"
    assert out["said"] == ["Some of your files could not be loaded. Trying again shortly."]
    assert [out["whole"], out["pictures"], out["files"], out["both"]] == [3, 3, 3, 3]
    assert out["quiet"] == [], "nothing is missing, so nothing is said"


def test_a_refused_bulk_tag_keeps_the_sheet():
    """The sheet needs a page to be built, so the lines that decide are read."""
    source = (JS_DIR / "library-bulk.js").read_text(encoding="utf-8")
    write = source.split("const write = async (body, label) => {")[1].split("\n    };\n")[0]
    assert "return false;" in write.split("catch (err) {")[1].split("}")[0]
    assert write.rstrip().endswith("return true;")
    assert "apply: (added, removed, message) => write({ add: added, remove: removed }, message)," in source
    sheet = (JS_DIR / "tag-manager.js").read_text(encoding="utf-8")
    assert "if (!saved) return;\n          close();\n          after?.();" in sheet
