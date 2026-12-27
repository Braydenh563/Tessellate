"""A note opened from another tab does not draw a standing Notes list again (L-general-3602).

Every row the window had built was drawn afresh for the one row that opens: a 227 ms task at 4x CPU on 3,000 notes, 151
with this, and the opened note reached in 626 ms from 885."""

from __future__ import annotations

import shutil

import pytest

from tests._js_run import function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STANDS = """
const flashEntry = {}, list = { dataset: {}, menu: null, querySelector() { return this.menu; } };
const $ = () => list, drawn = [], window = { entryItem() {} }, appState = { get: () => editing };
const [a, b, c] = [{ id: 1 }, { id: 2 }, { id: 3 }];
let noteSearch = "", editing = null, now = [[a, 0], [b, 0], [c, 1]], notesViewMode = "cards", scope = "All notes", _entriesLoadGeneration = 1;
const noteWindow = { list, mode: "cards", items: now.map((row) => [...row]), win: { again: (id) => (drawn.push(id), { id }) } };
const noteListScope = () => scope, orderedNotesForCurrentView = () => now, paginateNotesForDisplay = (rows) => rows, ensureCardCounts = () => {};
"""

BODY = """
const open = (before = {}) => {
  drawn.length = 0;
  list.dataset.stale = "1"; //: the sidebar's, owed until the tab is up
  const kept = flashEntry.inPlace(2, { of: "All notes", words: "", marked: { id: null, terms: [] }, ...before });
  return [kept, drawn.join(), list.dataset.stale || ""];
};
const out = { stands: open(), marked: open({ marked: { id: 3, terms: ["pear"] } }), searched: open({ words: "pear" }),
  other: open({ of: "Drafts" }), stale: open({ stale: "1" }) };
noteSearch = "pear"; out.kept = open(); noteSearch = ""; //: Back to a searched list: its words are to be marked
list.menu = {}; out.menu = open(); list.menu = null;
editing = 1; out.editing = open(); editing = null;
now = [[a, 0], [{ id: 2 }, 0], [c, 1]]; out.edited = open();
now = [[a, 0], [b, 0]]; out.fewer = open();
return out;
"""


def test_only_the_opened_row_is_drawn_when_the_list_stands():
    again = [False, "", "1"]
    assert run(function("capture-ask-more.js", "flashEntry.inPlace"), STANDS, BODY) == {
        "stands": [True, "2", ""],
        "marked": [True, "3,2", ""],  # the note opened before had its words marked
        "searched": again,
        "kept": again,
        "other": again,
        "stale": again,
        "menu": again,
        "editing": again,
        "edited": again,
        "fewer": again,
    }


def test_the_row_being_gone_to_is_never_folded_on_the_way():
    """The window folds a row far from the screen 300 ms after it was built, and on a slow computer that came before the
    scroll: the edge and the focus went to an empty shell."""
    stays = function("notes-list.js", "renderWindowed").split("stays: ", 1)[1].split("||", 2)
    assert "noteEngine.jumpId].includes(Number(li.dataset.id))" in stays[1]
