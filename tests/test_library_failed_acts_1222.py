"""A Library act the server refused is not reported as done (hunt 2026-12-22).

Archive, Restore, Unarchive and a file's Delete in the All view's kebab each
caught the failure, said so, and then said "Archived ..." as well: both toasts
stood side by side. In Images and Files a refused delete still took the tile
off the grid (nine pictures became eight, nine on the server).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_all_view_kebab_says_done_only_when_it_was():
    source = frontend_text("library.js")
    script = (
        """
const said = [];
let fail = true;
const apiJson = async () => { if (fail) throw new Error("busy"); return { undo_token: "t" }; };
const toast = (message, bad) => { said.push(bad ? "failed" : message); };
const voiceLine = (kind, words) => words, makeMenuItem = (label, title, run) => ({ label, run });
const confirmDialog = async () => true, libraryIsDoc = () => false, askAtlasAboutThing = () => {};
const pushRoutePairUndo = () => {}, pushBinPairUndo = () => {}, pushTokenUndo = (label, items, reload, message) => said.push(message); // its toast carries the Undo
const GO_TO_BIN = { promise: () => "" }, pushUndo = () => {}, nounCount = (n, w) => `${n} ${w}`, loadReminders = async () => {}, renderLibraryImagesGallery = async () => {};
const loadLibrary = async () => {}, loadEntries = async () => {}, refreshEntries = async () => {}, loadConversationList = async () => {};
"""
        + _function(source, "function binRoutes(item) {")
        + _function(source, "async function bringBack(items, more) {")
        + _function(source, "function libraryActions(item) {")
        + "libraryActions.door = (item) => ({ get: `/files/${item.id}`, del: `/files/${item.id}`, restore: \"/files/restore\" });\n"
        + """
(async () => {
  const acts = [[{ kind: "note" }, "Archive"], [{ kind: "archived", subtype: "note" }, "Restore"], [{ kind: "shelved", subtype: "note" }, "Unarchive"], [{ kind: "file" }, "Move to bin"]];
  const out = [];
  for (fail of [true, false]) for (const [item, word] of acts) {
    said.length = 0;
    await libraryActions({ id: 1, title: "x", ...item }).find((row) => row.label.endsWith(" " + word)).run();
    out.push([...said]);
  }
  console.log(JSON.stringify(out));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got[:4] == [["failed"]] * 4
    assert [len(said) for said in got[4:]] == [1, 1, 1, 1] and "failed" not in str(got[4:])


def test_a_refused_media_delete_keeps_the_tile_and_its_tick():
    source = frontend_text("library.js")
    one = source[source.index("  thumbDelete(t) {") :]
    one = one[: one.index("\n  },\n")]
    #: The act is media-acts.js's, shared with the viewer (L-general-4665): it answers false for a refusal, and the card stops there.
    refused = _function(source, "async function mediaDelete(row, repaint) {")
    assert "if (!gone) return false;" in refused
    assert re.search(r"if \(!\(await mediaActs\.remove\([^\n]*\)\)\) return;", one[: one.index("libraryMediaSelection.delete(")])
    many = _function(source, "async function bulkDeleteLibraryMedia() {")
    assert re.search(r"if \(!gone\) continue;.*\s+kept\.push\(.*\);\s+libraryMediaSelection\.delete\(mediaRowKey\(image\)\);", many)
    assert "libraryMediaSelection.clear()" not in many
    assert ": nounCount(kept.length" in many and "pushTokenUndo(`Deleted ${named}`, kept," in many, "the Undo step counts what went"
