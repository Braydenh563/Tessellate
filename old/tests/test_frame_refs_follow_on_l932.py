"""L-chat-932: a follow-on about a reminder, goal or document resolves on turn 2 from the frame's typed refs
(L-chat-821 echoes them; `ai/frame_refs.py` reads them). "move it to Friday", "delete it", "open it" are
proposed as the act with its Confirm card, never run unasked, with a model up or down (decision 75).
Clock fixed at Saturday 19 December 2026, 09:00."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import frame_refs
from tessellate.core.database import Goal, Reminder
from tessellate.core.database_models_more import Document
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 19, 9, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _frame(kind, i, **more):
    return {"note_ids": [], "refs": [{"kind": kind, "id": i}], "subject": "sam", **more}


def _history(kind, i, **more):
    return [{"question": "what is on for Sam", "answer": "Sam is on your list.", "frame": _frame(kind, i, **more)}]


def _reminder(session, text="Call Sam"):
    row = Reminder(text=text, due_at=datetime(2026, 12, 21, 9, 0))
    session.add(row)
    session.commit()
    return row


def _goal(session, title="Run 5k"):
    row = Goal(title=title)
    session.add(row)
    session.commit()
    return row


def _document(session, title="Trip plan"):
    row = Document(title=title, content="Fly on the 4th.")
    session.add(row)
    session.commit()
    return row


def _card(events):
    return next(e for e in events.get("act", []) if not e.get("done"))


# --- the reading, unit -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("question", "kind", "want"),
    [
        ("move it to Friday", "reminder", "move the reminder “Call Sam” to Friday"),
        ("snooze it until Friday at 9", "reminder", "move the reminder “Call Sam” to Friday at 9"),
        ("please reschedule that to tomorrow", "reminder", "move the reminder “Call Sam” to tomorrow"),
        ("delete it", "reminder", "cancel the reminder “Call Sam”"),
        ("open it", "reminder", "go to reminders"),
        ("delete it", "goal", "delete the Call Sam goal"),
        ("delete that", "document", "delete the document “Call Sam”"),
        ("open it", "document", "open the document “Call Sam”"),
    ],
)
def test_the_reading(session, question, kind, want):
    row = {"reminder": _reminder, "goal": _goal, "document": _document}[kind](session, "Call Sam")
    assert frame_refs.read(session, question, _history(kind, row.id)) == want


@pytest.mark.parametrize(
    "question",
    ["what is it", "move it", "delete it from the list", "tell me about Friday", "open the boiler note"],
)
def test_left_alone(session, question):
    row = _reminder(session)
    assert frame_refs.read(session, question, _history("reminder", row.id)) is None


def test_a_note_in_the_frame_or_two_refs_is_not_guessed_at(session):
    a, b = _reminder(session), _reminder(session, "Pay rent")
    two = [{"question": "q", "answer": "a", "frame": {"note_ids": [], "refs": [{"kind": "reminder", "id": a.id}, {"kind": "reminder", "id": b.id}]}}]
    with_note = [{"question": "q", "answer": "a", "frame": {"note_ids": [3], "refs": [{"kind": "reminder", "id": a.id}]}}]
    assert frame_refs.read(session, "delete it", two) is None
    assert frame_refs.read(session, "delete it", with_note) is None
    assert frame_refs.read(session, "delete it", []) is None


def test_a_gone_ref_is_not_acted_on(session):
    row = _reminder(session)
    row.deleted_at = NOW
    session.commit()
    assert frame_refs.read(session, "delete it", _history("reminder", row.id)) is None
    assert frame_refs.read(session, "delete it", _history("reminder", 9999)) is None


# --- through /chat/stream: a card, nothing run before Confirm --------------------------------------


def test_move_it_to_friday_proposes_the_reminder_move(client, session):
    row = _reminder(session)
    events = _ask(client, "move it to Friday", history=_history("reminder", row.id))
    card = _card(events)
    assert "Call Sam" in card["label"], card
    session.expire_all()
    assert session.get(Reminder, row.id).due_at.replace(tzinfo=None) == datetime(2026, 12, 21, 9, 0), "nothing changes before Confirm"
    _ask(client, "yes", history=[{"question": "move it to Friday", "answer": events["text"], "pending_act": card["label"], "pending_id": card["consent_id"]}])
    session.expire_all()
    assert session.get(Reminder, row.id).due_at.date().isoformat() == "2026-12-25"


def test_delete_it_proposes_and_binds_no_note(client, session):
    note = manager.create_entry(session, "# Call Sam\n\nAbout the trip.")
    row = _reminder(session)
    card = _card(_ask(client, "delete it", history=_history("reminder", row.id)))
    session.expire_all()
    assert "Call Sam" in card["label"] and session.get(Reminder, row.id).deleted_at is None
    assert manager.get_entry(session, note.id).deleted_at is None


@pytest.mark.parametrize("kind", ["goal", "document"])
def test_delete_it_proposes_the_goal_or_document(client, session, kind):
    row = _goal(session) if kind == "goal" else _document(session)
    name = "Run 5k" if kind == "goal" else "Trip plan"
    card = _card(_ask(client, "delete it", history=_history(kind, row.id)))
    assert name in card["label"], card


def test_the_model_up_path_reads_the_same_refs(client, session, fake_ollama):
    """Decision 75: the rewrite is in `take_up_offer`, before the model or the composer is chosen."""
    row = _reminder(session)
    card = _card(_ask(client, "delete it", history=_history("reminder", row.id)))
    assert "Call Sam" in card["label"], card
    session.expire_all()
    assert session.get(Reminder, row.id).deleted_at is None


# --- review of 11ce382a: stale frames, titles, lists, privacy ----------------------------------------


def test_only_the_answer_just_before_is_read(session):
    row = _reminder(session)
    stale = _history("reminder", row.id) + [{"question": "x", "answer": "y"}]
    assert frame_refs.read(session, "delete it", stale) is None
    assert frame_refs.read(session, "delete it", _history("reminder", row.id)) == "cancel the reminder “Call Sam”"


def test_a_title_with_to_or_a_verb_is_quoted_whole(session):
    row = _reminder(session, "Pay rent to Bob")
    assert frame_refs.read(session, "move it to friday", _history("reminder", row.id)) == "move the reminder “Pay rent to Bob” to friday"
    doc = _document(session, "Trip to Rome")
    assert frame_refs.read(session, "open it", _history("document", doc.id)) == "open the document “Trip to Rome”"


def test_a_title_with_to_moves_the_right_reminder_through_the_acts(client, session):
    row = _reminder(session, "Pay rent to Bob")
    card = _card(_ask(client, "move it to Friday", history=_history("reminder", row.id)))
    assert "Pay rent to Bob" in card["label"], card


def test_duplicate_titles_ask_which_and_pick_none(client, session):
    a, b = _reminder(session), _reminder(session)
    assert frame_refs.read(session, "delete it", _history("reminder", b.id)) is None
    events = _ask(client, "delete it", history=_history("reminder", b.id))
    assert "Which one" in events["text"] and not events.get("act"), events["text"]
    session.expire_all()
    assert {session.get(Reminder, a.id).deleted_at, session.get(Reminder, b.id).deleted_at} == {None}


def test_a_framed_list_is_read_as_a_list(session):
    """L-chat-934: the list's own words (kind first), never "the X list", which reads as a note."""
    row = Goal(title="Groceries", kind="list")
    session.add(row)
    session.commit()
    assert frame_refs.read(session, "delete it", _history("goal", row.id)) == "delete the list “Groceries”"


def _sealed(session, workspace):
    from tessellate.core.database import Space

    session.add(Space(id=workspace, name="P", is_private=False))
    session.commit()


def test_a_locked_space_reminder_is_refused_even_when_already_loaded(session):
    _sealed(session, "priv1")
    row = Reminder(text="Secret meds", due_at=datetime(2026, 12, 21, 9), workspace_id="priv1")
    session.add(row)
    session.commit()
    session.info["sealed_workspaces"] = {"priv1"}
    assert session.get(Reminder, row.id) is row, "the identity map still holds it: the case the review reproduced"
    assert frame_refs.read(session, "delete it", _history("reminder", row.id)) is None
    session.info.pop("sealed_workspaces")


def test_another_workspace_is_refused(session):
    _sealed(session, "other")
    row = Reminder(text="Not here", due_at=datetime(2026, 12, 21, 9), workspace_id="other")
    session.add(row)
    session.commit()
    session.info["workspace_id"] = "default"
    try:
        assert frame_refs.read(session, "delete it", _history("reminder", row.id)) is None
    finally:
        session.info.pop("workspace_id")


def test_a_private_locked_document_is_refused(session):
    row = _document(session, "Diary")
    row.is_private = True
    session.commit()
    assert frame_refs.read(session, "open it", _history("document", row.id)) is None
