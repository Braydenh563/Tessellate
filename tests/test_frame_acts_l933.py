"""L-chat-933/934: "rename it" on a framed reminder, goal, list or document, "open it" on a goal and "delete it" on a
list are acts with a Confirm card, nothing changed before it, Undo, with a model up or down (decision 75).
Clock fixed at Saturday 19 December 2026, 09:00."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands, frame_refs, rename_acts
from tessellate.core.database import Goal, Reminder
from tessellate.core.database_models_more import Document
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask
from tests.test_frame_refs_follow_on_l932 import _card, _document, _goal, _history, _reminder

NOW = datetime(2026, 12, 19, 9, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _list(session, title="Groceries"):
    row = Goal(title=title, kind="list")
    session.add(row)
    session.commit()
    return row


@pytest.mark.parametrize(
    ("said", "intent", "kind", "old", "new"),
    [
        ("rename the reminder “Pay rent to Bob” to Pay Bob", "reminder_rename", "reminder", "Pay rent to Bob", "Pay Bob"),
        ("rename the goal Run 5k to Run 10k", "goal_rename", "goal", "Run 5k", "Run 10k"),
        ("rename the list “Groceries” to Shopping", "goal_rename", "list", "Groceries", "Shopping"),
        ("please rename the Trip plan document to Rome trip", "doc_rename", "document", "Trip plan", "Rome trip"),
    ],
)
def test_the_reader(said, intent, kind, old, new):
    got = rename_acts.read(said)
    assert got and (got["intent"], got["kind"], got["old"], got["new"]) == (intent, kind, old, new)


@pytest.mark.parametrize("said", ["rename the gym note to Strength", "rename the Kitchen board to Reno", "rename it to X", "rename the tag gym to fit"])
def test_other_kinds_are_not_read_here(said):
    assert rename_acts.read(said) is None


def test_the_follow_on_sentences(session):
    r, g, d, li = _reminder(session), _goal(session), _document(session), _list(session)
    assert frame_refs.read(session, "rename it to Ring Sam", _history("reminder", r.id)) == "rename the reminder “Call Sam” to Ring Sam"
    assert frame_refs.read(session, "rename that to Run 10k", _history("goal", g.id)) == "rename the goal “Run 5k” to Run 10k"
    assert frame_refs.read(session, "rename it to Rome trip", _history("document", d.id)) == "rename the document “Trip plan” to Rome trip"
    assert frame_refs.read(session, "rename it to Shopping", _history("goal", li.id)) == "rename the list “Groceries” to Shopping"
    assert frame_refs.read(session, "open it", _history("goal", g.id)) == "go to goals"
    assert frame_refs.read(session, "delete it", _history("goal", li.id)) == "delete the list “Groceries”"


def test_a_locked_or_private_thing_is_not_renamed(session):
    d = _document(session, "Diary")
    d.is_private = True
    session.commit()
    assert frame_refs.read(session, "rename it to X", _history("document", d.id)) is None
    assert frame_refs.read(session, "rename it to X", _history("document", 9999)) is None


def test_rename_reminder_proposes_then_runs_and_undoes(client, session):
    row = _reminder(session)
    events = _ask(client, "rename it to Ring Sam", history=_history("reminder", row.id))
    card = _card(events)
    assert "Call Sam" in card["label"] and "Ring Sam" in card["label"], card
    session.expire_all()
    assert session.get(Reminder, row.id).text == "Call Sam", "nothing changes before Confirm"
    _ask(client, "yes", history=[{"question": "rename it to Ring Sam", "answer": events["text"], "pending_act": card["label"], "pending_id": card["consent_id"]}])
    session.expire_all()
    assert session.get(Reminder, row.id).text == "Ring Sam"
    assert session.get(Reminder, row.id).due_at.replace(tzinfo=None) == datetime(2026, 12, 21, 9, 0)
    back = rename_acts.run_step(session, "rename_reminder", {"reminder_id": row.id, "text": "Call Sam"})
    assert back["undo"]["arguments"]["text"] == "Ring Sam"


def test_rename_document_and_goal_and_list_propose_without_changing(client, session):
    d, g, li = _document(session), _goal(session), _list(session)
    for kind, row, new, was in (("document", d, "Rome trip", "Trip plan"), ("goal", g, "Run 10k", "Run 5k"), ("goal", li, "Shopping", "Groceries")):
        card = _card(_ask(client, f"rename it to {new}", history=_history(kind, row.id)))
        assert was in card["label"] and new in card["label"], card
    session.expire_all()
    assert (session.get(Document, d.id).title, session.get(Goal, g.id).title, session.get(Goal, li.id).title) == ("Trip plan", "Run 5k", "Groceries")


def test_confirming_the_document_and_goal_rename(client, session):
    d, g = _document(session), _goal(session)
    for kind, row, new in (("document", d, "Rome trip"), ("goal", g, "Run 10k")):
        events = _ask(client, f"rename it to {new}", history=_history(kind, row.id))
        card = _card(events)
        _ask(client, "yes", history=[{"question": "q", "answer": events["text"], "pending_act": card["label"], "pending_id": card["consent_id"]}])
    session.expire_all()
    assert session.get(Document, d.id).title == "Rome trip"
    assert session.get(Goal, g.id).title == "Run 10k"


def test_delete_it_on_a_list_proposes_the_list_delete(client, session):
    li = _list(session)
    card = _card(_ask(client, "delete it", history=_history("goal", li.id)))
    assert "Groceries" in card["label"] and "list" in card["label"], card
    session.expire_all()
    assert session.get(Goal, li.id) is not None


def test_a_list_delete_names_a_list_not_a_goal(client, session):
    _goal(session, "Groceries")
    out = _ask(client, "delete the list “Groceries”")
    assert not [e for e in out.get("act", []) if not e.get("done")], out


def test_open_it_on_a_goal_goes_to_goals(client, session):
    g = _goal(session)
    events = _ask(client, "open it", history=_history("goal", g.id))
    assert events.get("navigate") == "goals" or "goals" in str(events).lower(), events


def test_model_up_reads_the_same(client, session, fake_ollama):
    row = _reminder(session)
    card = _card(_ask(client, "rename it to Ring Sam", history=_history("reminder", row.id)))
    assert "Ring Sam" in card["label"], card


def test_the_rename_goes_through_commands_read():
    assert commands.read("rename the document “Trip plan” to Rome trip", NOW)["intent"] == "doc_rename"


@pytest.mark.parametrize(("said", "intent"), [
    ("rename the gol Learn Spanish to Learn Italian", "goal_rename"),
    ("rename the gaol Learn Spanish to Learn Italian", "goal_rename"),
    ("rename the remider Call Sam to Ring Sam", "reminder_rename"),
    ("rename the documnet Trip plan to Rome trip", "doc_rename"),
])
def test_one_slip_in_the_kind_word_still_reads(said, intent):
    """The typo-routing contract (`test_typo_routing`) reached the rename acts in CI only."""
    assert rename_acts.read(said)["intent"] == intent


@pytest.mark.parametrize("said", ["rename the last note to Spring", "rename the Lisa note to Lisa B", "rename the Harbor note to Harbour"])
def test_an_everyday_word_or_a_name_is_not_a_slipped_kind(said):
    assert rename_acts.read(said) is None
