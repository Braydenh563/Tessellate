"""Source text: the bulk sheet needs a page to be built, so its deciding lines are read; the gallery runs in node.

A refresh that fails once keeps the gallery, and refused bulk tags stay in their sheet (bug hunt 2026-12-22).

Images and Files are two lists. Either one failing (the six-second look included) counted as an empty list, so the page
showed nothing with nothing said. And the bulk tag sheet closed on a refused save, with the typed tags in it."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text
from tests._js_run import function, run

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


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_refused_bulk_tag_keeps_the_sheet():
    """The Library's Tags sheet, built by the shipped code with the server refusing once: the sheet and the words typed
    in it stay, and it closes on the Apply that saves."""
    source = "\n".join([function("library-bulk.js", "libraryMeta"), function("library-bulk.js", "libraryMetaTags"),
                        function("tag-manager.js", "tagChangeSheet")])
    seen = run(source, """
    const made = [], said = [], count = { closed: 0, after: 0, posts: 0 };
    const node = (tag) => {
      const n = { tag, on: {}, value: "", classList: { add() {} }, append() {}, appendChild() {}, focus() {},
        addEventListener: (type, fn) => { n.on[type] = fn; } };
      made.push(n);
      return n;
    };
    const document = { createElement: node }, setTimeout = () => 0;
    const openSheet = (opts) => opts.build(node("card"), () => { count.closed += 1; });
    const ensureModule = async () => {}, openTagSuggest = () => {}, smallButton = () => node("button"), setBusy = () => {};
    const nounCount = (n, noun) => `${n} ${noun}`, tagNamesWords = (tags) => tags.join(", ");
    const toast = (text) => said.push(text), toastAction = () => {}, pushUndo = () => ({}), settleUndoFromToast = () => {};
    const apiJson = async (url, init) => {
      if (!init) return { items: [] };
      if ((count.posts += 1) === 1) throw new Error("No room left.");
      return { changed: 1, before: [] };
    };
    """, """
    await libraryMeta("tags", "document", [3], () => { count.after += 1; });
    made.find((n) => n.tag === "input").value = "garden";
    const form = made.find((n) => n.tag === "form");
    await form.on.submit({ preventDefault() {} });
    const refused = { ...count };
    await form.on.submit({ preventDefault() {} });
    return [refused, count, said];
    """)
    refused, saved, said = seen
    assert refused == {"closed": 0, "after": 0, "posts": 1}
    assert saved == {"closed": 1, "after": 1, "posts": 2}
    assert said == ["No room left."]
