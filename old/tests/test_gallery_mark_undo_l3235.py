"""L-general-3235: undo of a rating or a flag shows on the card even after the gallery read again.

The server had the undone rating (0) while the card kept showing 4 stars: the
step wrote its answer to the row it was made on, and a read since had replaced
that row. The same stale row kept a deleted file's card up when the gallery
read again behind the "Delete?" question.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

LIBRARY = frontend_text("library.js")


def _block(head: str, end: str) -> str:
    at = LIBRARY.index(head)
    return LIBRARY[at : LIBRARY.index(end, at) + len(end)]


def test_the_undo_reaches_the_row_on_screen():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = (
        """
let libraryImagesCache = []; const steps = []; const puts = [];
function filterLibraryImagesGallery() {}
function toast(m) { throw new Error(m); }
function pushUndo(label, undo, redo) { steps.push({ undo, redo }); }
async function apiJson(path, o) { const b = JSON.parse(o.body); puts.push(path); const r = libraryImagesCache.find((x) => x.id === 7 && !x._isAttachment); return { rating: b.rating ?? r.rating, flagged: b.flagged ?? r.flagged }; }
"""
        + _block("filterLibraryImagesGallery.live = ", ";\n")
        + _block("filterLibraryImagesGallery.marks = (image) => {", "\n};\n")
        + """
(async () => {
  const read = (rating) => (libraryImagesCache = [{ id: 7, _isAttachment: true, rating: 1, flagged: false }, { id: 7, rating, flagged: false }]);
  read(0);
  await filterLibraryImagesGallery.marks(libraryImagesCache[1])[0].items[4].run();
  read(4);
  await steps[0].undo();
  const undone = libraryImagesCache.map((r) => r.rating);
  read(0);
  await steps[0].redo();
  console.log(JSON.stringify({ undone, redone: libraryImagesCache.map((r) => r.rating), puts }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["undone"] == [1, 0] and got["redone"] == [1, 4], "the file with the same number is another row"
    assert got["puts"] == ["/media/7/mark"] * 3


@pytest.mark.parametrize("file", ["library.js", "library-media-select.js"])
def test_a_deleted_file_leaves_by_the_row_on_screen(file):
    source = frontend_text(file)
    assert "libraryImagesCache.indexOf(filterLibraryImagesGallery.live(image))" in source
    assert "libraryImagesCache.indexOf(image)" not in source
