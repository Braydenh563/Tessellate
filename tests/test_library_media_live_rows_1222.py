"""The Images and Files grid keeps the rows its tiles were built from (hunt 2026-12-22).

`renderLibraryImagesGallery({ ifUnchanged: "skip" })` is the poll's six-second
look. It replaced `libraryImagesCache` with freshly parsed rows and then
returned without drawing, so every tile on screen held a row object the cache
no longer had. Measured in the browser after one such look: flagging a picture
reached the server and no flag was drawn, and a deleted picture stayed on the
grid, because `libraryImagesCache.indexOf(image)` was -1.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import filed_words_js, frontend_text


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


def _node(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


STUBS = """
let libraryImagesGen = 0, libraryImagesCache = [], libraryImagesLoaded = false, libraryImagesSignature = "";
let server = [], drawn = 0;
const MEDIA_PAGE_SIZE = 200;
const el = { classList: { add() {}, remove() {}, toggle() {} }, querySelector: () => null, replaceChildren() {} };
const $ = () => el;
const applyLibraryMediaView = () => {}, showSkeletons = () => {}, clearSkeletons = () => {};
const surfaceFailed = () => {}, surfaceRecovered = () => {}, isImageUrl = () => true;
const filterLibraryImagesGallery = () => { drawn += 1; };
const apiPagedList = async (url) => (url === "/media" ? JSON.parse(JSON.stringify(server)) : []);
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_look_that_changed_nothing_keeps_the_rows_on_screen():
    source = frontend_text("library.js")
    got = _node(
        STUBS
        + filed_words_js()
        + _function(source, "function libraryImagesFingerprint(rows) {")
        + _function(source, "async function renderLibraryImagesGallery(")
        + "renderLibraryImagesGallery.waits = renderLibraryImagesGallery.partly = () => false; renderLibraryImagesGallery.kept = () => () => null;"
        + """
(async () => {
  server = [{ id: 1, url: "/media/a.png", original_name: "a.png" }];
  await renderLibraryImagesGallery();
  const tileRow = libraryImagesCache[0];
  await renderLibraryImagesGallery({ ifUnchanged: "skip" });
  const kept = libraryImagesCache.indexOf(tileRow);
  const draws = [drawn];
  for (const change of [{ original_name: "b.png" }, { rating: 4 }, { flagged: true }]) {
    Object.assign(server[0], change);
    await renderLibraryImagesGallery({ ifUnchanged: "skip" });
    draws.push(drawn);
  }
  console.log(JSON.stringify({ kept, draws }));
})();
"""
    )
    assert got["kept"] == 0, "the tile's row is no longer the one in the cache"
    assert got["draws"] == [1, 2, 3, 4], "a rename, a rating or a flag made elsewhere is a change"
