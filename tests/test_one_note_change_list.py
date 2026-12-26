"""Source text: the list is patched in the page, so its code is lifted and run under node. A change to one note patches that note into the list, and the list is then what a full read would give.

Starring one note, duplicating it, tagging it or archiving it read the whole notebook again (audit
2026-12: two list requests and 284 KB gzipped for a star on 1,000 notes). Those paths now ask for the
note alone (`refreshEntries`, notes-list-load.js). Here the page's own code runs under node against the
real server's answers, and the list it holds after each change must equal the whole list, note for note
and in order: the filters, the sidebar's counts and the lists are all drawn from it."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

HARNESS = """
%(source)s
const calls = { full: 0, drawn: [] };
let allEntries = %(before)s, entriesComplete = true, _entriesLoadGeneration = 1, noteSearch = "";
const noteEngine = { body: {} }, notesRailCache = new Map(), referenceCountsCache = new Map(), reminderCountsCache = new Map();
const appState = { get: () => null }, $ = () => null, document = { getElementById: () => null };
const draw = (name) => () => { calls.drawn.push(name); };
const publishNotes = draw("notes"), renderStatusBar = draw("status"), renderSidebar = draw("sidebar"), loadCategories = draw("categories");
const renderEntries = async () => { calls.drawn.push("list"); }, fillCategoryOptions = () => {}, ensureMapChipsFor = () => {};
const heldNoteControl = () => null, restoreNoteControl = () => {};
async function loadMostUsed() {}
async function loadEntries() { calls.full += 1; }
async function api(url) {
  calls.url = url;
  return { json: async () => (%(answer)s), headers: { get: () => %(total)s } };
}
refreshEntriesNow(%(ids)s).then(() => process.stdout.write(JSON.stringify({ list: allEntries, calls })));
"""


def _function(name: str, file: str = "notes-list-load.js") -> str:
    text = (JS / file).read_text(encoding="utf-8")
    match = re.search(rf"^(?:async )?function {name}\(.*?^\}}", text, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def _patched(before: list, answer, ids: list[int]) -> dict:
    limit = re.search(r"^const NOTE_CARD_WHOLE = [^\n]*\nconst REFRESH_ENTRIES_MAX = \d+;", (JS / "notes-list-load.js").read_text(encoding="utf-8"), re.M)
    script = HARNESS % {
        "source": "\n".join([limit.group(0), _function("entryListOrder"), _function("refreshEntriesNow"), _function("linkNeighbours", "notes-list.js")]),
        "before": json.dumps(before),
        "answer": json.dumps(answer.json()),
        "total": json.dumps(answer.headers["X-Total-Count"]),
        "ids": json.dumps(ids),
    }
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _full(client) -> list:
    return client.get("/entries?limit=1000&preview=300&whole_upto=1200").json()


def _after(client, change, ids: list[int]) -> list:
    """The list the page holds after `change`, checked against the whole one."""
    before = _full(client)
    change()
    asked = client.get(f"/entries?ids={','.join(map(str, ids))}&preview=300&whole_upto=1200")
    got = _patched(before, asked, ids)
    assert got["calls"]["full"] == 0, "one note's change read the whole notebook"
    assert {"notes", "status", "sidebar", "list"} <= set(got["calls"]["drawn"])
    whole = _full(client)
    assert [e["id"] for e in got["list"]] == [e["id"] for e in whole]
    assert got["list"] == whole
    return whole


def test_the_list_after_a_star_a_tag_an_archive_and_an_undo_is_the_whole_list(client):
    made = [
        client.post("/entries", json={"content": f"note number {i}", "category": f"Cat {i % 3}", "tags": [f"tag{i % 4}"]}).json()["id"]
        for i in range(12)
    ]
    one = made[3]
    put = lambda body: lambda: client.put(f"/entries/{one}", json=body)  # noqa: E731
    pinned = _after(client, put({"pinned": True}), [one])
    assert pinned[0]["id"] == one
    unpinned = _after(client, put({"pinned": False}), [one])
    assert unpinned[0]["id"] != one
    tagged = _after(client, put({"tags": ["tag3", "new tag"]}), [one])
    assert sum("new tag" in e["tags"] for e in tagged) == 1
    untagged = _after(client, put({"tags": ["tag3"]}), [one])
    assert not any("new tag" in e["tags"] for e in untagged)
    archived = {e["id"] for e in _after(client, lambda: client.post(f"/entries/{one}/archive"), [one])}
    assert one not in archived
    back = {e["id"] for e in _after(client, lambda: client.post(f"/entries/{one}/unarchive"), [one])}
    assert one in back
    binned = {e["id"] for e in _after(client, lambda: client.delete(f"/entries/{one}"), [one])}
    assert one not in binned
    restored = {e["id"] for e in _after(client, lambda: client.post(f"/entries/{one}/restore"), [one])}
    assert one in restored


def test_a_duplicate_joins_the_list(client):
    client.post("/entries", json={"content": "the first", "category": "Work"})
    before = _full(client)
    copy = client.post("/entries", json={"content": "the first (copy)", "category": "Work"}).json()["id"]
    got = _patched(before, client.get(f"/entries?ids={copy}&preview=300&whole_upto=1200"), [copy])
    assert got["list"] == _full(client) and got["calls"]["full"] == 0


#: Files whose every change is to notes it names: what a card, its menu, a Library row, the map and a document each do to one note.
ONE_NOTE = (
    "entry-card.js",
    "entry-menu.js",
    "lightbox-actions.js",
    "note-properties.js",
    "graph-popup.js",
    "graph-popup-more.js",
    "graph-trace.js",
    "graph-minimap.js",
    "documents-backlinks.js",
    "documents-export-ops.js",
    "whiteboard-tree.js",
    "whiteboard-textedit.js",
    "tag-suggest.js",
    "library-render.js",
    "capture-upload.js",
    "gesture-kit.js",
    "skills.js",
    "media.js",
)


def test_a_one_note_action_never_reads_the_whole_notebook():
    left = {}
    for name in ONE_NOTE:
        lines = (JS / name).read_text(encoding="utf-8").split("\n")
        found = [line.strip() for line in lines if "loadEntries()" in line and not line.lstrip().startswith("//")]
        if found:
            left[name] = found
    assert left == {}
