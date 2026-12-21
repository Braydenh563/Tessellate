"""L-chat-947: a blank titled document with no model, "open my resume" finds the document before any note's words,
a goal's date rides its name, and "how is my golf goal going" says the steps done. Fixed clock throughout."""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from tessellate.ai import acts, commands, goal_asks, open_acts
from tessellate.core.database import Document, Goal
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _ask(client, text):
    with client.stream("POST", "/chat/stream", json={"question": text}) as r:
        return [json.loads(line) for line in r.iter_lines() if line.strip()]


def test_a_blank_titled_document_is_an_act_and_needs_no_model(client, session):
    parsed = acts.parse("create a document called Exam plan", NOW)
    assert parsed == {"intent": "make_document", "title": "Exam plan", "body": ""}
    planned = acts.preview(session, parsed)
    assert planned["card"]["label"] == "Make the blank document “Exam plan”"
    commands.run(session, planned["card"]["steps"])
    session.expire_all()
    assert [d.title for d in session.query(Document)] == ["Exam plan"]


@pytest.mark.parametrize("said", ["write me a report on my notes", "create a document about whales"])
def test_a_document_that_needs_writing_still_needs_a_model(said):
    parsed = acts.parse(said, NOW)
    assert not parsed or parsed["intent"] != "make_document"


@pytest.mark.parametrize(("said", "name"), [("open my resume", "resume"), ("open my gym plan", "gym plan")])
def test_my_title_is_read_as_an_open(said, name):
    got = open_acts.read(said)
    assert got and got["intent"] == "open_object" and got["name"] == name


@pytest.mark.parametrize("said", ["open my tasks", "open my notes", "open my passport notes", "open my lisbon note"])
def test_my_lists_stay_with_their_readers(said):
    assert open_acts.read(said) is None


def test_open_my_resume_offers_the_document_not_a_note_that_mentions_it(client, session):
    manager.create_entry(session, "# Internship applications\n\nUpdated my resume last week.")
    session.commit()
    made = client.post("/documents", json={"title": "Resume", "content": "x"})
    assert made.status_code == 201
    panel = next(e for e in _ask(client, "open my resume") if e["type"] == "panel" and e["panel"] == "open_items")
    assert [(i["kind"], i["title"]) for i in panel["items"]] == [("document", "Resume")]


@pytest.mark.parametrize(
    ("words", "iso"),
    [("june", "2027-06-30"), ("december", "2026-12-31"), ("1 march 2027", "2027-03-01"), ("15th of july", "2027-07-15"), ("2027-02-01", "2027-02-01"), ("soon", "")],
)
def test_a_target_date_is_read_from_the_words(words, iso):
    assert goal_asks.target_date(words, date(2026, 11, 20)) == iso


def test_a_goal_made_by_sentence_has_a_sentence_case_title_and_its_date(client, session):
    parsed = acts.parse("start a goal to save 5000 by june", NOW)
    assert (parsed["name"], parsed["when"]) == ("Save 5000", "june")
    planned = acts.preview(session, parsed)
    assert planned["card"]["steps"][0]["arguments"]["target_date"] == "2027-06-30"
    commands.run(session, planned["card"]["steps"])
    session.expire_all()
    goal = session.query(Goal).one()
    assert (goal.title, goal.target_date) == ("Save 5000", "2027-06-30")


def test_how_is_my_goal_going_says_steps_done_and_the_date(client, session):
    planned = acts.preview(session, acts.parse("make a goal called Golf handicap with steps book a lesson and play nine and log scores", NOW))
    commands.run(session, planned["card"]["steps"])
    goal = session.query(Goal).one()
    goal.target_date = "2027-06-30"
    session.commit()
    commands.run(session, acts.preview(session, acts.parse("tick book a lesson on the Golf handicap goal", NOW))["card"]["steps"])
    said = acts.preview(session, acts.parse("how is my golf goal going", NOW))["line"]
    assert said == "The goal “Golf handicap” has 1 of 3 steps done, target 30 June 2027. Next: play nine."


def test_add_to_my_resume_appends_to_the_document_named_resume(client, session):
    manager.create_entry(session, "# Internship applications\n\nSent my resume to PwC.")
    session.commit()
    client.post("/documents", json={"title": "Resume", "content": "Skills: Python"})
    planned = acts.preview(session, acts.parse("add a section about skills to my resume", NOW))
    step = planned["card"]["steps"][0]
    assert step["name"] == "edit_document"
    assert step["arguments"]["content"].startswith("Skills: Python\n\n")
