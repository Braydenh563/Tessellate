"""Act targets and slots (L-chat-342, audit composer #26). Fixed clock: Friday 30 October 2026, the audit-1030 notebook."""

from __future__ import annotations

import json

import pytest

import tests._seed_1030 as seed_1030


@pytest.fixture
def go(client, session, monkeypatch):
    seed_1030.seed(session)
    return seed_1030.asker(client, monkeypatch, chat=True)


def _act(events):
    return next((e for e in events if e.get("type") == "act"), {})


def test_bulk_tag_names_the_notes(go):
    text, events = go("tag my baking notes with food")
    assert all(title in text for title in ("Banana bread", "Sourdough loaf", "Sourdough starter")), text
    assert sorted(_act(events)["steps"][0]["arguments"]["note_ids"]) == [5, 6, 7]


def test_my_x_notes_are_tagged_or_titled_x_not_every_mention(go):
    #: Note 4 (Budget) is not tagged or titled fitness; the notes tagged fitness are.
    ids = _act(go("tag my fitness notes with health2")[1])["steps"][0]["arguments"]["note_ids"]
    assert 4 not in ids and {8, 9, 10} <= set(ids), ids


@pytest.mark.parametrize(("question", "day"), [("remind me about the exam the day before", "11 December"), ("set a reminder for Sara's birthday", "12 December")])
def test_a_reminder_about_a_dated_note_takes_its_day(go, question, day):
    text, _ = go(question)
    assert day in text and "What time" in text and text.endswith("?"), text


def test_the_day_offered_fills_the_reminder(go):
    q = "remind me about the exam the day before"
    said, _ = go(q)
    _t, events = go("11 December at 9am", history=[{"question": q, "answer": said}])
    assert "11 December" in _act(events).get("label", ""), json.dumps(events)[:300]


@pytest.mark.parametrize("question", ["cancel that", "undo that", "okay cancel that"])
def test_cancel_with_nothing_pending_says_so(go, question):
    text, events = go(question)
    assert "Nothing is waiting" in text and not _act(events), text


def test_a_repeat_that_exists_is_pointed_out(go, client):
    client.post("/reminders", json={"text": "Feed Mossy rainwater", "due_at": "2026-11-01T09:00:00", "recurring": "weekly"})
    text, events = go("remind me every Sunday to feed mossy")
    assert "already have a weekly reminder" in text and "Feed Mossy rainwater" in text, text


@pytest.mark.parametrize("question", ["every Sunday feed mossy", "feed mossy every Sunday"])
def test_a_bare_repeat_that_exists_is_pointed_out(go, client, question):
    client.post("/reminders", json={"text": "Feed Mossy rainwater", "due_at": "2026-11-01T09:00:00", "recurring": "weekly"})
    text, _ = go(question)
    assert "already have a weekly reminder" in text and "Feed Mossy rainwater" in text, text
