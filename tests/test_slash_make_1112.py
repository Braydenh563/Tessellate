"""Source text: L-chat-1112, the making commands L-chat-856 left: each with no model, typed or said.

The owner, 2026-10-12: "/ commands that make new objects, each also reachable by natural language".
856 left /journal and /daily, /idea, /template, /clip, /dictate, /event, /skill, /folder, the "in"
and "tagged" endings on a new note, a blank document, a board with no name, the made thing as
something to open, and /undo. Places open where the thing is made (`ai/place_acts.py`); the rest
are sentence commands (`ai/slash_make.py`). The page side is read as source text (answer-tools.js,
ask-compose.js), since a press there is the consent.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import commands, help_page, place_acts, slash, slash_make, slash_table
from tessellate.core.database import Category, Entry
from tessellate.entry import manager
from tests._app_js import app_js_text

NOW = datetime(2026, 10, 17, 12, 0)
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def notebook(session):
    manager.create_entry(session, "# Dentist\n\nBooked for Tuesday at 3pm.", "Travel")
    session.commit()
    return session


def _turn(client, question: str) -> list[dict]:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events: list[dict]) -> str:
    return "".join(e["delta"] for e in events if e.get("type") == "answer")


def _confirm(client, events: list[dict]) -> dict:
    card = next(e for e in events if e.get("type") == "act")
    assert not card.get("done"), "made before Confirm"
    response = client.post("/chat/command/run", json={"steps": card["steps"], "skipped": card.get("skipped") or [], "consent_id": card.get("consent_id")})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    ("typed", "sentence"),
    [
        ("/idea a garden by the shed", "create a note: a garden by the shed tagged idea"),
        ("/template Weekly with sections Wins, Misses", "make a template called Weekly with sections Wins, Misses"),
        ("/event gym Friday at 3pm", "add an event gym Friday at 3pm"),
        ("/skill Tidy: sort my notes", "save a skill called Tidy that sort my notes"),
        ("/skill Tidy that sorts my notes", "save a skill called Tidy that sorts my notes"),
        ("/folder Errands", "create a folder called Errands"),
        ("/clip https://example.com/page", "clip https://example.com/page"),
        ("/journal", "open today's note"),
        ("/daily", "open today's note"),
        ("/dictate", "start dictation"),
        ("/undo", "undo that"),
    ],
)
def test_each_command_is_its_sentence(typed, sentence):
    assert slash.spoken(typed) == sentence


@pytest.mark.parametrize(
    ("said", "intent"),
    [
        ("create a note: a garden tagged idea", "new_note"),
        ("make a template called Weekly with sections Wins, Misses", "make_template"),
        ("add an event gym Friday at 3pm", "event"),
        ("save a skill called Tidy that sort my notes", "make_skill"),
        ("make a skill called Tidy that sorts my notes", "make_skill"),
        ("create a skill called Tidy that sorts my notes", "make_skill"),
        ("create a folder called Errands", "create_category"),
    ],
)
def test_each_sentence_is_an_act_with_no_model(said, intent):
    found = commands.read(said, NOW)
    assert found and found["intent"] == intent, found


@pytest.mark.parametrize(
    ("said", "surface"),
    [
        ("open today's note", "todays-note"),
        ("open today's page", "todays-note"),
        ("open my journal", "todays-note"),
        ("show me my diary", "todays-note"),
        ("start dictation", "dictate"),
        ("create a board", "board-create"),
        ("make a new board", "board-create"),
        ("make a mind map", "board-create"),
        ("set up a whiteboard", "board-create"),
        ("start a document", "doc-new"),
        ("start a document called Budget", "doc-new"),
        ("clip https://example.com/page", "clip"),
    ],
)
def test_a_place_is_opened_where_the_thing_is_made(said, surface):
    found = commands.read(said, NOW)
    assert found == {**found, "intent": "navigate", "surface": surface}, found


@pytest.mark.parametrize("said", ["open my note", "open the note", "undo", "undo that", "create a board called Trip", "start a document called Budget: the plan"])
def test_a_place_does_not_take_what_another_act_reads(said):
    found = commands.read(said, NOW)
    assert not found or found["intent"] != "navigate", found


def test_the_navigate_event_carries_the_link_and_the_title(client, notebook):
    clip = next(e for e in _turn(client, "/clip https://example.com/page") if e.get("type") == "navigate")
    assert clip["surface"] == "clip" and clip["url"] == "https://example.com/page"
    doc = _turn(client, "/doc Budget")
    nav = next(e for e in doc if e.get("type") == "navigate")
    assert nav == {**nav, "surface": "doc-new", "title": "Budget"}
    assert "Budget" in _said(doc) and "Create" in _said(doc)
    assert _said(doc) == _said(_turn(client, "start a document called Budget"))
    for typed in ("/journal", "/daily", "/dictate", "create a board", "make a mind map"):
        events = _turn(client, typed)
        nav = next(e for e in events if e.get("type") == "navigate")
        assert _said(events).strip() == place_acts.LINES[nav["surface"]], typed
        assert not any(e.get("type") == "act" for e in events), typed


def test_tagged_and_in_on_a_new_note_set_its_tags_and_category(client, notebook):
    events = _turn(client, "create a note: pack the passport in Travel tagged trip and abroad")
    card = next(e for e in events if e.get("type") == "act")
    assert "in Travel" in card["label"] and "#trip #abroad" in card["label"], card["label"]
    _confirm(client, events)
    notebook.expire_all()
    made = notebook.query(Entry).order_by(Entry.id.desc()).first()
    assert made.content.strip() == "Pack the passport"
    assert notebook.get(Category, made.category_id).name == "Travel"
    assert set(json.loads(made.tags)) == {"trip", "abroad"}


def test_in_names_a_category_only_when_one_exists(notebook):
    found = commands.read("create a note: buy milk in the morning", NOW)
    planned = commands.plan(notebook, found)
    step = planned["card"]["steps"][0]["arguments"]
    assert step == {"content": "Buy milk in the morning"}
    assert notebook.query(Category).filter(Category.name == "Morning").count() == 0


def test_the_idea_command_makes_a_note_tagged_idea(client, notebook):
    _confirm(client, _turn(client, "/idea a garden by the shed"))
    notebook.expire_all()
    made = notebook.query(Entry).order_by(Entry.id.desc()).first()
    assert made.content.strip() == "A garden by the shed" and json.loads(made.tags) == ["idea"]


def test_the_made_note_is_named_so_the_card_can_open_it(client, notebook):
    result = _confirm(client, _turn(client, "/quick buy stamps"))
    assert len(result["made"]["note_ids"]) == 1 and not result.get("open")


def test_the_page_opens_each_place_and_the_made_note():
    js = app_js_text()
    places = js[js.index("const PLACES = {"):][:1200]
    for surface, call in (("todays-note", "openTodaysPage()"), ("dictate", '$("mic-chat")?.click()'),
                          ("board-create", 'revealFeature("board-create")'), ("doc-new", "createDocumentNamed(detail.title)"),
                          ("clip", "clipPastedLink(detail.url)")):
        assert surface in places and call in places, surface
    assert "web_search_enabled" in places, "a clip asks only with the web on"
    assert "else if (PLACES[surface]) PLACES[surface](detail);" in js
    compose = js[js.index("function renderActCard"):][:9000]
    assert 'smallButton("Open", "Open the note", () => flashEntry(made.note_ids[0]))' in compose
    assert "result.open ? null : result.made" in compose
    quick = (ROOT / "frontend/js/quick-note.js").read_text(encoding="utf-8")
    assert "clipPastedLink" in quick[quick.index("Object.assign(window, { announceSavedNote"):][:200]
    assert '"clipPastedLink"' in js[js.index("quickNote: [\"openQuickNote\""):][:120], "a stand-in loads it on first use"


def test_the_registry_the_guide_and_the_help_hold_the_new_commands(client, notebook):
    new = ("idea", "template", "event", "skill", "folder", "clip")
    assert set(new) <= set(slash_table.MAKE) and set(slash_table.PLACES) == set(slash_make.PLACED)
    for name in new:
        said = slash.answer(notebook, f"/{name}", NOW, typed_only=True)
        assert said == slash_make.GUIDE[name] and said.startswith("Say "), (name, said)
    assert slash.answer(notebook, "/clip not a link", NOW, typed_only=True) == slash_make.GUIDE["clip"]
    rows = {row["name"] for row in client.get("/chat/commands").json()["commands"]}
    assert set(new + slash_table.PLACES) <= rows
    body = help_page.flat(slash_table.make_topic()["body"])
    assert all(f"/{name}" in body for name in new + slash_table.PLACES) and "tagged idea" in body and len(body) < 1900
    for line in list(slash_make.GUIDE.values()) + list(place_acts.LINES.values()):
        assert "!" not in line and "\u2014" not in line and line[0].isupper()


def test_undo_takes_back_the_last_confirmed_card(client, notebook):
    """/undo is "undo that": the chat's own take-back of the last card it ran (`composer_cancel.undo_reply`)."""
    _confirm(client, _turn(client, "/quick buy stamps"))
    notebook.expire_all()
    before = notebook.query(Entry).filter(Entry.deleted_at.is_(None)).count()
    said = _said(_turn(client, "/undo"))
    notebook.expire_all()
    assert said.startswith("Undone:") and notebook.query(Entry).filter(Entry.deleted_at.is_(None)).count() == before - 1, said
