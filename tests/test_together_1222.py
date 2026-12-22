"""Source text: the wiring between classic scripts cannot be imported, so those checks read the frontend;
what the pickers and the server answer is run, in node and through the client.

The app's features use each other (owner, 2026-12-22: "all features in the app need to be better
integrated together even to the finest detail"). The map is scratchpad/audit-1222/together.md.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock

from tessellate.core import deps
from tessellate.core.database import Entry, EntryLink
from tessellate.entry import manager_wiki

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _recording(client, title: str, entry_id: int | None = None) -> int:
    made = client.post("/recordings", json={"title": title, "mime": "audio/webm", "entry_id": entry_id}).json()
    client.post(
        f"/recordings/{made['id']}/chunk",
        files={"file": ("chunk.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 60, "audio/webm")},
        data={"duration_ms": "1000"},
    )
    done = client.post(f"/recordings/{made['id']}/finish", json={"duration_ms": 1000, "peaks": [0.1], "markers": []})
    assert done.status_code == 200, done.text
    return made["id"]


def _listed(client) -> dict[int, dict]:
    return {row["id"]: row for row in client.get("/recordings").json()["recordings"]}


def test_a_recording_names_the_note_it_is_in(client):
    note = client.post("/entries", json={"content": "# Standup\n\nwords"}).json()["id"]
    inside, alone = _recording(client, "Take one", note), _recording(client, "Take two")
    rows = _listed(client)
    assert rows[inside]["note"] == {"id": note, "title": "Standup", "private": False}
    assert rows[alone]["note"] is None
    client.delete(f"/entries/{note}")
    assert _listed(client)[inside]["note"] is None, "a binned note is not somewhere to go"


def test_a_recording_in_a_private_note_says_so_without_its_title(client):
    headers = {"X-Auth-Token": client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]}
    client.headers.update(headers)
    note = client.post("/entries", json={"content": "# Salary talk\n\nwords"}).json()["id"]
    take = _recording(client, "Take", note)
    client.post(f"/entries/{note}/privacy", json={"private": True})
    assert _listed(client)[take]["note"] == {"id": note, "title": "", "private": True}


#: pick-things.js with the app around it stubbed: two of each list, one of each about something private.
_WORLD = r"""
const LIBRARY_PICK_SOURCES = [{ kind: "link", label: "Bookmarks", icon: () => "ph:globe", path: "/bookmarks" }];
const pickLibraryItemDialog = () => {};
const prefsCache = {};
const note = (id, content, extra) => ({ id, content, ...extra });
const allEntries = [note(1, "# Launch sync", { properties: { type: ["meeting"] } }), note(2, "# Launch secret", { is_private: true, properties: { type: ["meeting"] } })];
const LISTS = {
  "/bookmarks": [{ id: 4, url: "https://example.com/a b", title: "Launch [guide]" }],
  "/reminders?include_done=false": [{ id: 5, text: "Launch call" }, { id: 6, text: "Launch hidden", private: true }, { id: 7, text: "Launch space", notice: { text: "A private reminder" } }],
};
const apiPagedList = async (path) => LISTS[path];
const apiJson = async (path) => path === "/goals" ? { goals: [{ id: 3, title: "Launch goal" }] } : { recordings: [{ id: 8, title: "Launch take" }, { id: 9, title: "Launch whisper", note: { private: true } }] };
const clipText = (text) => text;
const noteNamePlain = (text) => text.replace(/^# /, "");
const routeHashFor = (kind, id) => `#/${kind}/${id}`;
let surface = "note";
const editorSurfaceKind = () => surface;
const editorMenuState = { start: 0, textarea: { value: "" } };
const offerToCreateWikiTarget = { make: (kind, name) => made.push([kind, name]) };
const made = [];
"""


def _things(body: str):
    source = (JS / "pick-things.js").read_text(encoding="utf-8")
    script = f"{_WORLD}\n{source}\n(async () => {{ const wait = () => new Promise((r) => setTimeout(r, 5)); const rows = pickLibraryItemDialog.linkRows; {body} }})();"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_the_link_list_finds_goals_reminders_recordings_and_bookmarks():
    got = _things('rows("launch", []); await wait(); console.log(JSON.stringify(rows("launch", []).map((r) => [r.hint, r.markdown || r.value])));')
    assert got[:4] == [
        ["goal", "[Launch goal](#/goal/3)"],
        ["reminder", "[Launch call](#/reminder/5)"],
        ["recording", "[Launch take](#/recording/8)"],
        ["bookmark", "[Launch guide](https://example.com/a%20b)"],
    ]
    assert not [row for row in got if re.search("hidden|space|whisper|secret", row[1])], "a private thing is never offered"


@needs_node
def test_an_embedded_recording_is_its_player_and_the_rest_stay_links():
    got = _things('editorMenuState.textarea.value = "![[launch"; editorMenuState.start = 1; rows("launch", []); await wait(); console.log(JSON.stringify(rows("launch", []).map((r) => r.value || r.markdown)));')
    assert "Launch take" in got and "[Launch goal](#/goal/3)" in got


@needs_node
def test_a_name_nothing_has_can_be_created_from_the_link_list():
    got = _things(
        'rows("Zebra", []); await wait(); const all = rows("Zebra", []); all[0].after(); const exact = rows("Zebra", [{ value: "zebra" }]);'
        'const block = rows("Zebra#^a", []); surface = "chat"; console.log(JSON.stringify([all.map((r) => [r.label, r.value]), made, exact, block, rows("launch", [])]));'
    )
    assert got[0] == [["Create note “Zebra”", "Zebra"], ["Create document “Zebra”", "Zebra"]]
    assert got[1] == [["note", "Zebra"]]
    assert got[2:] == [[], [], []], "not for a name that exists, a block's address, or in a prompt"


def test_the_slash_menu_offers_the_things_the_app_keeps():
    editor = frontend_text("editor.js")
    for kind in ("meeting", "new-meeting", "goal", "reminder", "recording"):
        assert f'thing("{kind}"' in editor
    for kind in ("board", "link", "file", "image", "view", "type"):
        assert f'editorInsertThing(t, "{kind}")' in editor, kind
    assert "offerToCreateWikiTarget.make(choice, wanted)" in editor, "one way to make what a link names"


# --- a category or a tag changed: everything filed under it follows, not the notes alone ------------


def _filed_document(client, title: str, category: str, tags: list[str]) -> int:
    doc = client.post("/documents", json={"title": title, "content": "words"}).json()["id"]
    done = client.post("/library/meta/bulk", json={"kind": "document", "ids": [doc], "add": tags, "category": category})
    assert done.status_code == 200, done.text
    return doc


def _meta(client, doc: int) -> dict:
    return client.get("/library/meta", params={"kind": "document", "ids": str(doc)}).json()["items"][0]


def _category_id(client, name: str) -> int:
    return next(c["id"] for c in client.get("/categories").json() if c["name"] == name)


def test_deleting_a_category_a_document_is_in_works_and_unfiles_it(client):
    doc = _filed_document(client, "Plan", "Trips", [])
    done = client.delete(f"/categories/{_category_id(client, 'Trips')}")
    assert done.status_code == 200, done.text
    assert _meta(client, doc)["category"] is None


def test_a_merged_category_takes_its_documents_along(client):
    doc = _filed_document(client, "Plan", "Trips", [])
    _filed_document(client, "Other", "Travel", [])
    done = client.put(f"/categories/{_category_id(client, 'Trips')}", json={"name": "Travel"})
    assert done.status_code == 200, done.text
    assert _meta(client, doc)["category"] == "Travel"


def test_a_tag_renamed_merged_or_removed_changes_documents_and_links_too(client):
    client.post("/entries", json={"content": "a note", "tags": ["food"]})
    doc = _filed_document(client, "Menu", "Home", ["food", "week"])
    link = client.post("/bookmarks", json={"url": "https://example.com", "title": "Recipes", "tags": ["food"]}).json()["id"]

    def links() -> list[str]:
        rows = client.get("/bookmarks").json()
        return next(b["tags"] for b in (rows if isinstance(rows, list) else rows["bookmarks"]) if b["id"] == link)

    renamed = client.post("/tags/rename", json={"old": "food", "new": "meals"}).json()
    assert renamed["also"] == 2
    assert sorted(_meta(client, doc)["tags"]) == ["meals", "week"] and links() == ["meals"]
    client.post("/tags/restore", json={"notes": renamed["before"], "library": renamed["library"]})
    assert sorted(_meta(client, doc)["tags"]) == ["food", "week"] and links() == ["food"]
    client.post("/tags/delete", json={"name": "food"})
    assert _meta(client, doc)["tags"] == ["week"] and links() == []


# --- a board named by its id, the way the board picker writes it --------------------------------------


def test_a_board_link_by_id_is_a_backlink(client):
    board = client.post("/whiteboard/boards", json={"name": "House jobs"}).json()["id"]
    note = client.post("/entries", json={"content": f"see [[board:{board}|House jobs]]"}).json()["id"]
    with deps.get_db().session() as session:
        assert (note, board) in {(row.source_entry_id, row.target_entry_id) for row in session.query(EntryLink)}
        session.get(Entry, board).is_private = True
        session.flush()
        assert manager_wiki.find_by_wiki_name(session, f"board:{board}") is None, "a private board is not named"


def test_a_meeting_is_found_with_words_not_its_properties_fence(client):
    client.post("/entries", json={"content": "---\ntype: Meeting\n---\n# Launch sync\n\nBring the budget"})
    hit = next(h for h in client.get("/search", params={"q": "launch"}).json()["hits"] if h["kind"] == "meeting")
    assert hit["snippet"] == "Bring the budget"


# --- a name opens the thing, not the tab it lives in --------------------------------------------------


@pytest.mark.parametrize(
    ("name", "wanted"),
    [
        ("dashboard-cards.js", "flashReminder(reminder.id)"),
        ("chat-agent.js", "open: (item) => flashReminder(item.id)"),
        ("dashboard-cards.js", 'flashReminder.one("goal", goal.id)'),
        ("timeline-detail.js", "flashReminder(row.id)"),
        ("timeline-detail.js", 'flashReminder.one("goal", row.id)'),
        ("timeline-calendar.js", 'flashReminder.one("goal", row.id)'),
        ("notifications.js", 'action: { open: "reminder", id: reminder.id }'),
        ("status.js", 'action: { open: "reminder", id: reminder.id }'),
        ("meetings.js", "flashReminder(item.reminder_id)"),
        ("contacts.js", "flashReminder(e.id)"),
        ("reply-kit.js", "reminder: () => flashReminder(item.id)"),
        ("meetings-recordings.js", "flashEntry(rec.note.id)"),
        ("reminder-edit.js", 'editField("About"'),
    ],
)
def test_a_row_opens_the_thing_it_names(name, wanted):
    assert wanted in (JS / name).read_text(encoding="utf-8")


def test_the_palette_knows_every_kind_the_finder_does():
    finder = frontend_text("search.js").split("const FINDER_KINDS = [")[1].split("\n];")[0]
    kinds = set(re.findall(r'key: "(\w+)"', finder)) - {"action"}
    palette = (JS / "palette-objects.js").read_text(encoding="utf-8").split("const PALETTE_OPEN = {")[1].split("\n  };")[0]
    assert kinds <= set(re.findall(r"^    (\w+): \{", palette, re.M))


def test_nothing_matched_offers_the_words_as_a_note():
    assert "finderState.kinds.makeOffer(box, query)" in (JS / "search.js").read_text(encoding="utf-8")
    kinds = (JS / "search-kinds.js").read_text(encoding="utf-8")
    assert 'offerToCreateWikiTarget.make("note", wanted)' in kinds
