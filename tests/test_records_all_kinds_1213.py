"""Source text: the last four tests read the frontend scripts, as the suite runs no browser
(the cards were measured in the real app instead); the rest assert behaviour.

Every stored item in Matching records and Chat's sources, not only notes.

The owner, 2026-12-13: "documents and graphs and all items should appear in the
matching records in the ask tab and also as sources in the chat if they are
relevant or are a match, not just notes", then "also diagrams and recordings and
files and images and more".

Before (measured, model off, "glacier survey" over a note, a document, a diagram
and a map): the answer cited document 1, Matching records listed note 2 and map
3 only; the diagram was never found. A document's id is its own table's, so the
rows carry `kind` and a saved turn names them "kind:id". Fixed clock throughout."""

from __future__ import annotations

import datetime as dt
import json
import re

import pytest

from tests._app_js import app_js_text, frontend_text
from tests._clock import pin_clock
from tests.test_ask_owner_1213 import _ask

NOW = dt.datetime(2026, 12, 13, 10, 0)


def _rows(meta: dict) -> list[tuple]:
    return [(r.get("kind"), r["id"]) for r in meta["raw_results"]]


@pytest.fixture
def notebook(session, client, monkeypatch):
    pin_clock(monkeypatch, NOW)
    ids = {"note": client.post("/entries", json={"content": "Glacier walk with the survey team was cold."}).json()["id"]}
    client.post("/entries", json={"content": "Met Sam for coffee and talked about the garden."})
    ids["doc"] = client.post("/documents", json={"title": "Glacier survey report", "content": "The glacier survey measured the moraine retreat."}).json()["id"]
    ids["diagram"] = client.post("/documents", json={"title": "Glacier survey flow", "content": "graph TD\n  glacier --> survey", "file_type": "mmd"}).json()["id"]
    ids["map"] = client.post("/whiteboard/boards", json={"name": "Glacier survey plan", "type": "map"}).json()["id"]
    ids["board"] = client.post("/whiteboard/boards", json={"name": "Glacier survey wall", "type": "board"}).json()["id"]
    return (lambda q: _ask(client, q)), ids


def test_documents_diagrams_boards_and_maps_are_matching_records_with_their_kind(notebook):
    ask, ids = notebook
    rows = _rows(ask("glacier survey")["meta"][-1])
    assert (None, ids["note"]) in rows, rows
    for kind in ("doc", "diagram", "board"):
        want = {"doc": "document"}.get(kind, kind)
        assert (want, ids[kind]) in rows, (kind, rows)
    #: At most three matched documents, boards and maps are read (`MATCHED_SOURCES`),
    #: so the map is asked for by the words only it holds.
    assert ("map", ids["map"]) in _rows(ask("glacier survey plan")["meta"][-1])


def _seed_item(session, kind: str, note_id: int) -> int:
    from tessellate.core.database import Attachment, Bookmark, Goal, MediaUpload, Reminder
    from tessellate.core.database_models_more import Recording

    made = {
        "recording": lambda: Recording(title="Glacier survey call", filename="g.webm", state="saved",
                                       segments=json.dumps([{"start": 0, "end": 2, "text": "the moraine is moving"}])),
        "image": lambda: MediaUpload(filename="glacier-01.png", original_name="glacier.png", caption="Glacier survey photo"),
        "file": lambda: Attachment(entry_id=note_id, filename="glacier-survey-budget.pdf", stored_name="g-stored", mime="application/pdf", size=2048),
        "bookmark": lambda: Bookmark(url="https://example.org/ice", title="Glacier survey data"),
        "reminder": lambda: Reminder(text="Send the glacier survey", due_at=dt.datetime(2026, 12, 20, 9)),
        "goal": lambda: Goal(title="Finish the glacier survey"),
    }[kind]()
    session.add(made)
    session.commit()
    return made.id


@pytest.mark.parametrize("kind", ["recording", "image", "file", "bookmark", "reminder", "goal"])
def test_a_stored_item_whose_words_hold_the_question_is_listed_with_its_kind(notebook, session, kind):
    ask, ids = notebook
    item = _seed_item(session, kind, ids["note"])
    meta = ask("glacier survey")["meta"][-1]
    hit = [r for r in meta["raw_results"] if r.get("kind") == kind]
    assert [r["id"] for r in hit] == [item], _rows(meta)
    #: Its title, the card's label words and where the opener goes.
    assert hit[0]["title"] and hit[0]["category"], hit[0]


def test_an_item_holding_only_some_of_the_words_is_not_listed(notebook, session):
    ask, ids = notebook
    _seed_item(session, "goal", ids["note"])
    rows = _rows(ask("glacier budget")["meta"][-1])
    assert not [r for r in rows if r[0] == "goal"], rows


def test_the_listed_items_keep_a_cap(notebook, session):
    from tessellate.api import chat_items

    ask, ids = notebook
    for kind in ("recording", "image", "file", "bookmark", "reminder", "goal"):
        _seed_item(session, kind, ids["note"])
    rows = _rows(ask("glacier survey")["meta"][-1])
    assert len([r for r in rows if r[0] in chat_items.LISTED_KINDS]) == chat_items.LISTED_CAP, rows


def test_a_reopened_ask_turn_keeps_its_documents_and_items(notebook, client, session):
    ask, ids = notebook
    rec = _seed_item(session, "recording", ids["note"])
    live = _rows(ask("glacier survey")["meta"][-1])
    turn_id = client.get("/ask-history?limit=1").json()["turns"][0]["id"]
    again = client.get(f"/ask-history/{turn_id}").json()
    assert _rows(again) == live, (_rows(again), live)
    assert ("recording", rec) in live and ("document", ids["doc"]) in live


def test_items_from_two_tables_with_one_id_are_two_rows_live_and_reopened(notebook, client, session):
    """An attachment and an upload are both id 1: each row names its index source, and a saved turn keeps both."""
    ask, ids = notebook
    file_id, image_id = _seed_item(session, "file", ids["note"]), _seed_item(session, "image", ids["note"])
    assert file_id == image_id
    live = [(r.get("kind"), r.get("kind_source"), r["id"]) for r in ask("glacier survey")["meta"][-1]["raw_results"] if r.get("kind") in ("file", "image")]
    assert sorted(live) == [("file", "attachments", file_id), ("image", "media_images", image_id)], live
    turn_id = client.get("/ask-history?limit=1").json()["turns"][0]["id"]
    again = [(r.get("kind"), r.get("kind_source"), r["id"]) for r in client.get(f"/ask-history/{turn_id}").json()["raw_results"] if r.get("kind")]
    assert [row for row in again if row[0] in ("file", "image")] == live, again


def test_a_recent_mode_answer_lists_what_it_cites(session, client, monkeypatch):
    """L-chat-663: a mixed note plus document answer over the newest-notes
    fallback listed the newest notes, not the cited ones."""
    pin_clock(monkeypatch, NOW)
    client.post("/entries", json={"content": "Met Sam for coffee and talked about the garden."})
    doc = client.post("/documents", json={"title": "Moraine report", "content": "The moraine moved four metres."}).json()["id"]
    meta = _ask(client, "what do I know about moraine")["meta"][-1]
    assert meta["search_mode"] != "recent", meta["search_mode"]
    assert _rows(meta) == [("document", doc)], _rows(meta)


# --- the frontend: a kind label and the item's own opener --------------------


def test_a_record_row_says_its_kind_and_opens_the_item():
    cite = frontend_text("js/answer-cite.js")
    #: The finder's own table of kinds and openers (search.js), not a second one.
    assert re.search(r"FINDER_KINDS\.find\(", cite) and "FINDER_OPEN[entry.kind]" in cite
    assert 'ensureModule("search")' in cite
    assert "li.dataset.kind = entry.kind" in cite
    assert re.search(r'chip\("ph:[\w-]+ " \+|kindChip', cite)


def test_chat_sources_list_every_kind_with_its_opener():
    kit = app_js_text()
    assert re.search(r"isItemRow\(entry\)", kit)
    assert "openRecordItem(entry)" in kit


def test_a_document_row_never_takes_a_notes_number_or_badge():
    js = app_js_text()
    #: citeKey keeps a document's, a recording's and a note's numbers apart.
    assert re.search(r"function citeKey\(kind, id\)[\s\S]{0,400}diagram", js)
    for name in ("ask-compose.js", "ask-history.js", "chat-turn.js"):
        assert "isItemRow(entry) ? null : matchReasonBadge(matchInfo[entry.id], scored)" in frontend_text(f"js/{name}"), name
    assert 'li[data-id]:not(.row-shell):not([data-kind])' in frontend_text("js/notes-list-load.js")


def test_a_cited_item_opens_itself_never_the_note_of_its_number():
    """A mark or an evidence card for a cited recording (or document, file, goal) reads and opens that
    item by its own table's id: `byId` holds notes, and note 1 is not recording 1 (L-chat-666)."""
    cite, ground, kit = frontend_text("js/answer-cite.js"), frontend_text("js/answer-ground.js"), frontend_text("js/answer-kit.js")
    assert re.search(r'function isItemRow\(entry\) \{\s*return !!entry\?\.kind && !\["note", "board", "map"\]', cite)
    assert "const entry = item ? undefined : byId.get(g.note_id)" in cite and "address: citedAddress(g)" in cite
    #: By the table the id is in (L-general-551: an attachment and an upload can share id 1).
    assert re.search(r"function citedAddress\(g\)[\s\S]{0,300}routeHashFor\(g\.kind, g\.note_id, g\.kind_source\)", cite)
    assert "item || board ? Kit.openRecordItem({ kind: g.kind, id: g.note_id, kind_source: g.kind_source" in ground
    assert "filter((g) => !Kit.isItemRow(g) && g.label && !listed.has(g.note_id))" in kit
