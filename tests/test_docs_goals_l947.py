"""L-chat-947: documents and goals asked for from chat, model off, fixed clock (Saturday 19 December 2026)."""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock


@pytest.fixture
def go(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    client.post("/documents", json={"title": "Resume", "content": "Name\nExperience"})
    client.post("/goals", json={"title": "Golf handicap goal", "target_date": "2027-03-01", "items": [{"text": "book lessons", "done": True}, {"text": "play 10 rounds"}, {"text": "buy clubs", "done": True}]})

    def ask(question):
        text, events = "", []
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
            for line in response.iter_lines():
                if line.strip():
                    event = json.loads(line)
                    events.append(event)
                    text += event.get("delta", "") if event.get("type") == "answer" else ""
        return text, events

    return ask


def _act(events):
    return next((e for e in events if e.get("type") == "act"), {})


def test_a_titled_document_is_made_blank_without_a_model(go):
    text, events = go("create a document called Exam plan")
    step = _act(events)["steps"][0]
    assert step["name"] == "create_document" and step["arguments"] == {"title": "Exam plan", "content": ""}, text


def test_a_document_about_something_still_needs_a_model(go):
    text, events = go("write a document called study guide about the unit")
    assert "needs a model" in text and not _act(events)


def test_open_my_resume_opens_the_document_not_a_note(go):
    text, events = go("open my resume")
    panel = next(e for e in events if e.get("type") == "panel")
    assert [(i["kind"], i["title"]) for i in panel["items"]] == [("document", "Resume")], text


def test_open_my_notes_phrases_still_search_notes(go):
    text, events = go("open my lecture notes")
    assert "Lecture 5 accruals" in text and not any(e.get("type") == "panel" and e["items"][0]["kind"] == "document" for e in events)


def test_a_section_is_added_to_the_document_not_a_note(go):
    _, events = go("add a section about skills to my resume")
    step = _act(events)["steps"][0]
    assert step["name"] == "edit_document" and step["arguments"]["content"].endswith("## Skills"), events


def test_a_goal_with_a_day_gets_its_target_date_and_a_capital(go):
    text, events = go("start a goal to save 5000 by june")
    args = _act(events)["steps"][0]["arguments"]
    assert args["goal"] == "Save 5000" and args["target_date"] == "2027-06-30", text


def test_how_is_my_goal_going_reads_steps_and_the_day(go):
    text, _ = go("how is my golf goal going")
    assert "2 of 3 steps done" in text and "1 March 2027" in text, text
