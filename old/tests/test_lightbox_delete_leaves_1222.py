"""Deleting a picture from the viewer takes it out of the viewer (hunt 2026-12-22).

`buildMoreMenu` keeps its AI rows in a local `items`, and the Delete row below
spliced that local instead of the viewer's own list. Measured on five pictures:
after Delete the server had four and the viewer still read "2 of 5" on the
deleted one, its strip still held five thumbnails, and the last picture deleted
never closed the viewer. The gallery behind it kept the tile too.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_delete_and_rename_in_the_viewer_reach_its_list_and_the_gallery():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = (JS_DIR / "lightbox-read.js").read_text(encoding="utf-8")
    chip = (JS_DIR / "picture-name.js").read_text(encoding="utf-8")
    script = (
        """
const document = { activeElement: null };
const window = { openLightbox: { parts: {} }, };
const promptDialog = async () => "new.png";
let modelStatus = null, rows = [], painted = 0;
const kebabMenu = (r) => { rows = r; return { remove() {}, contains: () => false, querySelector: () => null }; };
const confirmDialog = async () => true, toast = (m) => { throw new Error(m); };
const apiJson = async () => ({ undo_token: "t", original_name: "new.png" });
const pushTokenUndo = () => {}, pushRequestUndo = () => {}, voiceLine = () => "";
const renderLibraryImagesGallery = async () => { painted += 1; };
//: media-acts.js, the card's own rename and delete, stood in for: its requests are not this test's subject.
const lazyScript = async () => true;
const mediaActs = { rename: async (row, next) => next, remove: async () => true };
"""
        + chip[chip.index("  function renamedTo("):chip.index("\n  }\n", chip.index("  function renamedTo(")) + 5]
        + "const pictureName = { renamed: renamedTo }, attachmentExt = (n) => (/\\.([a-z0-9]+)$/i.exec(n) || [])[1] || '';\n"
        + source
        + """
(async () => {
  const items = [1, 2, 3].map((id) => ({ id, filename: `p${id}.png` }));
  const seen = [];
  const lb = { items, index: 1, closed: 0, topActions: { insertBefore() {} }, renderInfo() {}, overlay: { isConnected: true },
    img: { classList: { contains: () => false } }, shownText: () => "", nameOf: (item) => item.filename, mediaId: (item) => item.id, openTabRow: { label: "Open in a new tab" }, canOpenBeside: () => false };
  lb.show = (i) => { lb.index = (i + items.length) % items.length; seen.push(items[lb.index].id); lb.syncMoreMenu(items[lb.index]); };
  lb.close = () => { lb.closed += 1; };
  window.openLightbox.parts.menu(lb);
  lb.syncMoreMenu(items[1]);
  const run = (word) => rows.find((r) => r.label.includes(word)).run();
  await run("Rename");
  const afterRename = painted;
  await run("Delete"); await run("Delete"); await run("Delete");
  console.log(JSON.stringify({ seen, left: items.length, closed: lb.closed, afterRename, painted }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["left"] == 0, "the deleted pictures are still in the viewer's list"
    assert got["seen"] == [3, 1], "after a delete the viewer shows the next picture"
    assert got["closed"] == 1, "deleting the last one closes the viewer"
    assert got["afterRename"] == 1 and got["painted"] == 4, "the gallery behind it is drawn again"
