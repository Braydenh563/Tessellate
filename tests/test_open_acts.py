"""Source text: the reply panel is drawn by `reply-kit.js` in a browser; the planner half is asserted as behaviour and the text pins the one drawing call.

Open a thing by name (owner, 2026-12-05): `Open "Test Document"` was answered as a topic summary. The reader
(`ai/open_acts.py`) finds the verb, the kind and the name; the planner answers with a button per match
(`open_items` reply panel, reply-kit.js `replyOpenPanel`). No model is involved, so Ask and Chat agree.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import acts, commands, open_acts
from tessellate.entry import manager

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 5, 12, 0)


@pytest.mark.parametrize(("text", "kind", "name"), [
    ('Open "Test Document"', "document", "Test"),
    ("open the Test Document", "document", "Test"),
    ("go to Test Document", "document", "Test"),
    ("show me the test board", "board", "test"),
    ("find the mind map Roadmap", "map", "Roadmap"),
    ("open the note Dentist visit", "note", "Dentist visit"),
    ("open dentist", None, "dentist"),
])
def test_the_reader_finds_kind_and_name(text, kind, name):
    got = open_acts.read(text)
    assert got and (got["intent"], got["kind"], got["name"]) == ("open_object", kind, name)
    assert acts.parse(text, NOW)["intent"] == "open_object"


@pytest.mark.parametrize("text", ["show me my tasks", "find passport", "find notes about passport", "open the note about the boiler", "open settings", "what is on my calendar",
    "Open https://bread.example/ and tell me what it says", "go to www.bread.example", "open up http://bread.example/rye"])
def test_what_is_not_an_open_stays_with_its_own_reader(text):
    assert open_acts.read(text) is None


def test_settings_and_note_searches_keep_their_acts():
    assert commands.read("open settings", NOW)["intent"] == "navigate"
    assert commands.read("find notes about passport", NOW)["intent"] == "find"


def _make(client, session):
    manager.create_entry(session, "# Dentist visit\n\nTuesday at 4.")
    session.commit()
    for title in ("Test Document", "Budget 2026", "Budget 2027"):
        made = client.post("/documents", json={"title": title, "content": "x"})
        assert made.status_code == 201
    for name, kind in (("Test Board", "board"), ("Roadmap", "map")):
        made = client.post("/whiteboard/boards", json={"name": name, "type": kind})
        assert made.status_code == 201


def _ask(client, text, **body):
    events = []
    with client.stream("POST", "/chat/stream", json={"question": text, **body}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return events


def _shown(events):
    line = next(e["delta"] for e in events if e["type"] == "answer")
    panel = next((e["items"] for e in events if e["type"] == "panel" and e["panel"] == "open_items"), [])
    return line, panel


def test_one_match_is_a_line_and_one_button(client, session):
    _make(client, session)
    line, items = _shown(_ask(client, 'Open "Test Document"', notes_only=True))
    assert line == "That is the document “Test Document”."
    assert [(i["kind"], i["title"]) for i in items] == [("document", "Test Document")]


def test_the_kind_said_picks_a_board_or_a_mind_map(client, session):
    _make(client, session)
    assert _shown(_ask(client, "show me the test board", notes_only=True))[1][0]["kind"] == "board"
    assert _shown(_ask(client, "find the mind map Roadmap", notes_only=True))[1][0]["kind"] == "map"


def test_several_matches_are_a_short_list_with_a_button_each(client, session):
    _make(client, session)
    line, items = _shown(_ask(client, "open the budget document", notes_only=True))
    assert line == "2 things match “budget”. Pick one to open it:"
    assert [i["title"] for i in items] == ["Budget 2026", "Budget 2027"]


def test_a_note_is_offered_by_its_title_and_no_match_offers_nothing(client, session):
    _make(client, session)
    assert _shown(_ask(client, "open dentist", notes_only=True))[1][0]["kind"] == "note"
    line, items = _shown(_ask(client, "find the document nothing", notes_only=True))
    assert items == [] and line == "I found no document called “nothing”."


def test_chat_and_ask_answer_alike(client, session):
    _make(client, session)
    assert _shown(_ask(client, "go to Test Document", notes_only=True)) == _shown(_ask(client, "go to Test Document", notes_only=False))


def test_a_private_note_is_never_offered(client, session):
    from tessellate.core.database import Entry

    _make(client, session)
    entry = manager.create_entry(session, "# Hidden thing\n\nx")
    session.get(Entry, entry.id).is_private = True
    session.commit()
    assert open_acts.plan(session, open_acts.read("open hidden thing")).get("open") is None


def test_a_model_up_gives_the_same_buttons(ai_client, session):
    _make(ai_client, session)
    line, items = _shown(_ask(ai_client, 'Open "Test Document"', notes_only=True))
    assert items and items[0]["title"] == "Test Document"


def test_the_panel_opens_through_the_apps_own_path():
    js = (ROOT / "frontend/js/reply-kit.js").read_text(encoding="utf-8")
    assert "open_items" in js and "function replyOpenPanel(" in js
    body = js[js.index("function replyOpenPanel("):][:1800]
    assert 'ensureModule("libraryList")' in body and "openLibraryItem(" in body
