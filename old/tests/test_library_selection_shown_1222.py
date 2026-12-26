"""A Library selection is of what the list shows (hunt 2026-12-22).

The Notes list has kept this rule since INBOX 432 and the Documents list prunes
too. The other three did not: two pictures ticked in Images, then Files opened,
read "2 selected" over a list with nothing ticked, and Delete took both unseen
pictures. The All view did it through a search and a kind chip (three selected
over no results), Bookmarks through its search, tags and folders.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}", start) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_hidden_row_leaves_and_a_kept_row_is_the_fresh_one():
    source = frontend_text("library.js")
    script = (
        "const toggleLibrarySelection = {};\n"
        + _function(source, "toggleLibrarySelection.keep = ")
        + """
const keyOf = (row) => row.id;
const map = new Map([[1, { id: 1, title: "old" }], [2, { id: 2 }]]);
const set = new Set([1, 2]);
const rows = [{ id: 1, title: "new" }, { id: 3 }];
const left = [toggleLibrarySelection.keep(map, rows, keyOf), toggleLibrarySelection.keep(map, rows, keyOf), toggleLibrarySelection.keep(set, rows, keyOf)];
console.log(JSON.stringify({ left, map: [...map.values()], set: [...set] }));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == {
        "left": [True, False, True],
        "map": [{"id": 1, "title": "new"}],
        "set": [1],
    }


@pytest.mark.parametrize(
    ("head", "call"),
    [
        ("function renderLibrary(options) {", "keep(librarySelection, items, libraryKeyOf)"),
        ("function filterLibraryImagesGallery() {", "keep(libraryMediaSelection, images, mediaRowKey)"),
        ("function filterBookmarks() {", "keep(libraryLinksSelection, visible, (b) => b.id)"),
    ],
)
def test_each_list_asks_as_it_draws(head, call):
    source = frontend_text("library.js")
    body = source[source.index(head) :]
    assert f"toggleLibrarySelection.{call}" in body[: body.index("\n}\n")]
