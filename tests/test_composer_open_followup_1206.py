"""Source text: one check reads that the page sends the chip to replyOpenNow, a click path the Python suite cannot drive; the rest drive the routes.

The 'Open "title"' follow-on opens the item (L-chat-313).

The owner, 2026-12-06: under an answer the chip 'Open “I had three lectures
for my…”' was sent as a question and answered "found 0 notes". A chip that
names an item opens it, typed or clicked, whole title or a cut one.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import open_acts
from tessellate.core import clock
from tessellate.core.database import Document
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)
LECTURE = "I had three lectures for my cloud computing unit today, all on containers and orchestration."


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 6))


@pytest.fixture
def notebook(session):
    lecture = manager.create_entry(session, LECTURE)
    manager.create_entry(session, "Gym\n\nPush day: bench press and dips.")
    session.add(Document(title="Cloud assignment plan", content="Steps for the CAB432 assignment."))
    session.commit()
    return lecture


def _opened(events: dict) -> list[dict]:
    """The things the turn opens at once: an `open_items` panel marked `open_now` (reply-kit.js)."""
    return [i for e in events.get("panel", []) if e.get("panel") == "open_items" and e.get("open_now") for i in e.get("items") or []]


@pytest.mark.parametrize("chip", [
    "Open “I had three lectures for my…”",
    "Open “I had three lectures for my...”",
    "open “I had three lectures for my cloud computing unit”",
])
def test_a_cut_title_in_quotes_names_its_note(session, notebook, chip):
    parsed = open_acts.read(chip)
    assert parsed is not None, chip
    found = open_acts.plan(session, parsed).get("open") or []
    assert [r["id"] for r in found] == [notebook.id], (chip, found)


CHIP = "Open \u201cI had three lectures for my\u2026\u201d"


def test_the_chip_typed_opens_the_note_never_a_search(client, notebook):
    events = _ask(client, CHIP, history=[{"question": "what did I write today", "answer": "You wrote two notes."}])
    said = events["text"]
    assert "0 notes" not in said and "found no" not in said.lower(), said
    assert [r.get("id") for r in _opened(events)] == [notebook.id], (said, events.get("panel"))


def test_a_model_opens_it_too(ai_client, fake_ollama, notebook):
    """Decision 75: with a model up the chip was read as a question and nothing opened."""
    events = _ask(ai_client, CHIP, history=[{"question": "what did I write today", "answer": "You wrote two notes."}])
    assert [r.get("id") for r in _opened(events)] == [notebook.id], (events["text"], events.get("panel"))


def test_a_document_chip_opens_the_document(client, notebook, session):
    doc = session.query(Document).one()
    events = _ask(client, "Open \u201cCloud assignment plan\u201d", history=[])
    assert [(r.get("kind"), r.get("id")) for r in _opened(events)] == [("document", doc.id)], (events["text"], events.get("panel"))


def test_find_stays_a_choice(client, notebook):
    """"find" may mean a list: its buttons wait for a press."""
    events = _ask(client, "find the document Cloud assignment plan", history=[])
    assert not _opened(events), events.get("panel")


def test_the_page_opens_what_the_turn_opens():
    """Chat, Ask and the palette open an `open_now` panel's one item as the turn arrives; a reloaded turn
    draws its button only (drawAnswerPanels never opens)."""
    from pathlib import Path

    from tests._app_js import app_js_text

    assert "function replyOpenNow(event)" in app_js_text()
    for name in ("chat-turn-stream.js", "ask-compose.js", "palette.js"):
        text = (Path(__file__).resolve().parents[1] / "frontend" / "js" / name).read_text(encoding="utf-8")
        assert "onPanel: (event) => { replyOpenNow(event);" in text, name
