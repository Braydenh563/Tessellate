"""Undo and Redo of a bookmark delete touch exactly those bookmarks (hunt 2026-12-22).

Redo found the links again by address, so with two copies of one address saved,
delete one, Undo, Redo took both: "Keep one of each" followed by those two keys
lost the copy that was kept. And Undo posted back every link asked for, so one
the server had refused to delete came back as a second copy. Since L-general-3330
Undo takes the same rows out of the bin, so the fake server keeps one.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_redo_takes_the_restored_rows_and_undo_only_what_went():
    source = frontend_text("library.js")
    start = source.index("async function deleteBookmarksWithUndo(links) {")
    body = source[start : source.index("\n}\n", start) + 3]
    script = (
        """
let db = [[1, "https://a.example"], [2, "https://a.example"], [3, "https://b.example"]].map(([id, url]) => ({ id, url, title: `t${id}` }));
const bin = new Map(), GO_TO_BIN = {};
let stuck = 3, step = null, bookmarksCache = [];
const libraryLinksSelection = new Map();
const apiJson = async (path, { method }) => {
  const id = Number(path.match(/[0-9]+/)[0]);
  if (path === `/bin/bookmark/${id}/restore` && method === "POST") { db.push(bin.get(id)); return {}; }
  if (method !== "DELETE" || path !== `/bookmarks/${id}`) throw new Error(path);
  if (id === stuck) throw new Error("busy");
  bin.set(id, db.find((b) => b.id === id));
  db = db.filter((b) => b.id !== id);
};
const renderBookmarks = async () => { bookmarksCache = [...db]; };
const toast = () => {}, toastName = (t) => t, nounCount = (n, w) => `${n} ${w}`;
const offerUndo = (label, message, undo, redo) => (step = { undo, redo });
"""
        + body
        + """
(async () => {
  await deleteBookmarksWithUndo(db.filter((b) => b.id !== 1));
  const out = [db.map((b) => b.title)];
  for (const way of ["undo", "redo", "undo", "redo"]) { await step[way](); out.push(db.map((b) => b.title)); }
  console.log(JSON.stringify(out));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    gone, back = ["t1", "t3"], ["t1", "t3", "t2"]
    assert json.loads(out.stdout) == [gone, back, gone, back, gone]
