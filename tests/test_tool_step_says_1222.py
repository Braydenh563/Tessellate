"""Source text: the row is drawn by page JS; the server half below runs for real.

A tool step says what happened, in words (audit 2026-12-22 b1 harness): a refused or failed call was
"Finished 1 step" with a tick under its code name, and a call that only waits for the person was "Used a tool"."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import agent, tools
from tessellate.core.database import Entry
from tests._app_js import app_js_text
from tests.test_harness_plan_card import _Models, _Scripted


def _run(session, call: dict) -> list[dict]:
    return list(agent.run_agent(session, "What does my boiler note say?", [], _Models(), _Scripted([[call]])))


def _note(session, **fields) -> int:
    note = Entry(content="# Boiler\n\nService due.", tags="[]", **fields)
    session.add(note)
    session.commit()
    return note.id


def _last_row(events: list[dict]) -> dict:
    """The final state of the first row a tool drew: in the plan event when the card was drawn after it."""
    plan = next(e for e in events if e.get("type") == "plan")
    return {"text": plan["steps"][0], **plan["states"]["0"]}


def test_every_tool_has_words_and_none_is_its_code_name():
    from tessellate.ai import tool_says

    for name in tools.TOOLS:
        said = tool_says.said(name)
        assert said and "_" not in said and said[0].islower(), name
        #: "delete a note", "list your tags", never the bare "delete note".
        assert re.search(r"\b(?:a|an|the|your|you|for|in|to|text|this|flashcards|on|back|notes|out|what|how|up|again)\b", said), said


def test_a_private_note_is_said_as_a_missing_one_and_not_ticked(session, unlocked_vault):
    """ "Could not open a private note" told whoever asked for an id that there is one."""
    said = []
    for note_id in (_note(session, is_private=True), 99999):
        events = _run(session, {"name": "get_note", "arguments": {"note_id": note_id}})
        tool = next(e for e in events if e.get("type") == "tool")
        row = _last_row(events)
        assert tool["ok"] is False and row["state"] == "failed"
        said.append((tool["label"], row["text"]))
    assert said[0] == said[1] and "private" not in str(said)


def test_a_tool_that_does_not_exist_is_said_plainly(session):
    events = _run(session, {"name": "fly_kite", "arguments": {}})
    tool = next(e for e in events if e.get("type") == "tool")
    assert tool["label"] == "ph:warning Tried something the app cannot do"
    assert _last_row(events)["state"] == "failed"


@pytest.mark.parametrize("name", ["delete_note", "pin_note"])
def test_a_call_that_waits_is_waiting_not_done(session, name):
    events = _run(session, {"name": name, "arguments": {"note_id": _note(session)}})
    row = _last_row(events)
    assert row["state"] == "waiting" and row["text"].startswith("Waiting for you: ")


def test_the_page_counts_the_steps_that_failed():
    js = app_js_text()
    assert "event.error || event.label" not in js  # the row's words, not the note written for the model
    assert "failed`" in js and "entry.failed === entry.count" in js
    #: A round that only failed has no reason: the group stops nothing by it.
    assert 'state !== "failed" || !reason || !entry.group' in js


def test_the_why_lines_do_not_credit_notes_nobody_used():
    """It said "The model wrote it from the notes found" and, two lines on, "Cited none of them by line"."""
    from tessellate.ai import why

    marks = {"read": 0.1, "searched": 0.2, "answered": 1.0, "done": 1.1}
    made = {"intent": "notes", "mode": "hybrid", "matched": 5, "composed": False, "model": "m", "marks": marks}
    said = [row["text"] for row in why.lines(used=0, **made)]
    assert "The model, m, wrote it. It was given the notes found." in said
    assert "It names none of them, so check it against them." in said
    assert "The model, m, wrote it from the notes found." in [row["text"] for row in why.lines(used=2, **made)]
