"""LEDGER L-chat-944: "it" right after something the chat just made is that thing, by its id.

After a confirmed "new note: the plumber is coming on tuesday", "add to it: ...", "tag it home",
"rename it to ..." and "move it to Home" each asked "Which note do you mean?". A done act now
writes what it made or changed (a note id, or a reminder, goal or document ref) into the turn's
frame: the typed yes sends it as the turn's frame, Confirm's reply carries it and the page echoes
it on that turn. The next act said with "it", "that" or "that note" binds that id, never a title
search, with a model up or down (CHAT_PLAN decision 75). Client input: the id is read again, so a
binned or private note is not reached. Fixed clock."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime

import pytest

from tessellate.ai import frame_refs
from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 19, 9, 0)
NEW = "new note: the plumber is coming on tuesday"

FOLLOW_ONS = [
    ("add to it: bring cash", "edit_note"),
    ("append to that note: bring cash", "edit_note"),
    ("add bring cash to it", "edit_note"),
    ("tag it home", "tag_note"),
    ("tag that note home", "tag_note"),
    ("rename it to plumber visit", "edit_note"),
    ("rename that to plumber visit", "edit_note"),
    ("move it to Home", "edit_note"),
    ("move that note to Home", "edit_note"),
    ("pin it", "pin_note"),
    ("pin that one", "pin_note"),
    ("delete it", "delete_note"),
    ("delete that", "delete_note"),
    ("archive this note", "archive_note"),
]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _card(events) -> dict:
    cards = [e for e in events.get("act", []) if not e.get("done")]
    assert cards, events["text"]
    return cards[0]


def _ids(card: dict) -> set[int]:
    out: set[int] = set()
    for step in card["steps"]:
        args = step["arguments"]
        out |= {args["note_id"]} if "note_id" in args else set(args.get("note_ids") or [])
    return out


def _typed_yes(client, question=NEW) -> tuple[list[dict], dict]:
    """The note made by a typed yes; (the history the page sends next, the yes turn's events)."""
    first = _ask(client, question)
    card = _card(first)
    yes = _ask(client, "yes", history=[{"question": question, "answer": first["text"], "pending_act": card["label"], "pending_id": card["consent_id"]}])
    frame = (yes.get("frame") or [{}])[-1].get("frame")
    turns = [{"question": question, "answer": first["text"]}, {"question": "yes", "answer": yes["text"], **({"frame": frame} if frame else {})}]
    return turns, yes


def _confirmed(client, question=NEW) -> tuple[list[dict], dict]:
    """The note made by the Confirm button; (the history the page sends next, the run's reply)."""
    first = _ask(client, question)
    card = _card(first)
    ran = client.post("/chat/command/run", json={"steps": card["steps"], "skipped": [], "consent_id": card["consent_id"]}).json()
    turn = {"question": question, "answer": first["text"], "done_act": card["label"], **({"frame": ran["made"]} if ran.get("made") else {})}
    return [turn], ran


# --- what a done act made, unit ------------------------------------------------------------------


@pytest.mark.parametrize(("steps", "undo", "want"), [
    ([{"name": "create_note", "arguments": {"content": "x"}}], [{"name": "delete_note", "arguments": {"note_id": 7}}], {"note_ids": [7], "refs": []}),
    ([{"name": "tag_note", "arguments": {"note_ids": [3], "add": ["home"]}}], [], {"note_ids": [3], "refs": []}),
    ([{"name": "edit_note", "arguments": {"note_id": 4, "category": "Home"}}], [{"name": "edit_note", "arguments": {"note_id": 4}}], {"note_ids": [4], "refs": []}),
    ([{"name": "create_reminder", "arguments": {"text": "x"}}], [{"name": "delete_reminder", "arguments": {"reminder_id": 9}}], {"note_ids": [], "refs": [{"kind": "reminder", "id": 9}]}),
    ([{"name": "create_document", "arguments": {"title": "x"}}], [{"name": "delete_document", "arguments": {"document_id": 2}}], {"note_ids": [], "refs": [{"kind": "document", "id": 2}]}),
])
def test_what_a_done_act_made(steps, undo, want):
    assert frame_refs.made(steps, undo) == want


@pytest.mark.parametrize(("steps", "undo"), [
    ([{"name": "delete_note", "arguments": {"note_id": 7}}], [{"name": "restore_note", "arguments": {"note_id": 7}}]),
    ([{"name": "delete_reminder", "arguments": {"reminder_id": 9}}], [{"name": "restore_reminder", "arguments": {"reminder_id": 9}}]),
    ([{"name": "set_theme", "arguments": {"theme": "dark"}}], []),
])
def test_a_binned_thing_or_a_setting_is_nothing_to_point_at(steps, undo):
    assert frame_refs.made(steps, undo) == {}


# --- the typed yes ---------------------------------------------------------------------------------


def test_a_typed_yes_frames_the_note_it_made(client, session):
    turns, _yes = _typed_yes(client)
    assert turns[-1]["frame"]["note_ids"] and turns[-1]["frame"]["refs"] == []


@pytest.mark.parametrize(("said", "tool"), FOLLOW_ONS)
def test_it_after_a_typed_yes_is_the_note_made(client, session, said, tool):
    turns, _yes = _typed_yes(client)
    made = turns[-1]["frame"]["note_ids"]
    card = _card(_ask(client, said, history=turns))
    assert [s["name"] for s in card["steps"]] == [tool] and _ids(card) == set(made), card


def test_open_it_opens_the_note_made(client, session):
    turns, _yes = _typed_yes(client)
    events = _ask(client, "open it", history=turns)
    read = [e["arguments"] for e in events.get("tool", []) if e["name"] == "get_note"]
    assert read == [{"note_id": turns[-1]["frame"]["note_ids"][0]}], events["text"]


def test_yes_after_the_follow_on_runs_it(client, session):
    turns, _yes = _typed_yes(client)
    note_id = turns[-1]["frame"]["note_ids"][0]
    asked = _ask(client, "tag it home", history=turns)
    card = _card(asked)
    done = _ask(client, "yes", history=[*turns, {"question": "tag it home", "answer": asked["text"], "pending_act": card["label"], "pending_id": card["consent_id"]}])
    session.expire_all()
    assert "home" in manager.get_entry(session, note_id).tags, done["text"]
    assert done["frame"][-1]["frame"]["note_ids"] == [note_id], "the note it changed is still it"


# --- the Confirm button ----------------------------------------------------------------------------


def test_confirm_replies_with_what_it_made(client, session):
    _turns, ran = _confirmed(client)
    assert ran["made"]["note_ids"] == [ran["undo"][0]["arguments"]["note_id"]]


@pytest.mark.parametrize(("said", "tool"), FOLLOW_ONS)
def test_it_after_confirm_is_the_note_made(client, session, said, tool):
    turns, ran = _confirmed(client)
    card = _card(_ask(client, said, history=turns))
    assert [s["name"] for s in card["steps"]] == [tool] and _ids(card) == set(ran["made"]["note_ids"]), card


def test_the_id_picks_the_note_made_among_two_of_one_title(client, session):
    """A title search would ask which of the two; the id does not."""
    older = manager.create_entry(session, "The plumber is coming on tuesday")
    session.commit()
    turns, ran = _confirmed(client)
    card = _card(_ask(client, "tag it home", history=turns))
    assert _ids(card) == set(ran["made"]["note_ids"]) and older.id not in _ids(card)


def test_with_a_model_up_it_is_the_same_note(client, session, fake_ollama):
    """Decision 75: the binding is in `take_up_offer`, before the model or the composer is chosen."""
    turns, ran = _confirmed(client)
    card = _card(_ask(client, "tag it home", history=turns))
    assert _ids(card) == set(ran["made"]["note_ids"]), card


# --- a reminder made -------------------------------------------------------------------------------


def test_it_after_a_reminder_made_is_that_reminder(client, session):
    turns, _yes = _typed_yes(client, "remind me to call the dentist tomorrow at 9am")
    row = session.query(Reminder).one()
    assert turns[-1]["frame"] == {"note_ids": [], "refs": [{"kind": "reminder", "id": row.id}]}
    card = _card(_ask(client, "move it to Friday", history=turns))
    assert "call the dentist" in card["label"].lower(), card


# --- the frame is client input ---------------------------------------------------------------------


def _framed(note_id: int) -> list[dict]:
    return [{"question": NEW, "answer": "Done.", "done_act": "Make a new note", "frame": {"note_ids": [note_id], "refs": []}}]


def test_a_binned_note_is_not_it(client, session):
    note = manager.create_entry(session, "The plumber is coming on tuesday")
    session.commit()
    manager.soft_delete_entry(session, note)
    events = _ask(client, "tag it home", history=_framed(note.id))
    assert not [e for e in events.get("act", []) if note.id in _ids(e)], events


def test_a_private_note_is_not_it(client, session):
    note = manager.create_entry(session, "The plumber is coming on tuesday")
    note.is_private = True
    session.commit()
    events = _ask(client, "tag it home", history=_framed(note.id))
    assert not [e for e in events.get("act", []) if note.id in _ids(e)], events


def test_an_attached_note_wins_over_the_frame(client, session):
    made = manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    events = _ask(client, "tag it home", history=_framed(made.id), note_ids=[other.id])
    assert not [e for e in events.get("act", []) if made.id in _ids(e)], "the turn is about the attached note, not the framed one"


@pytest.mark.parametrize("said", ["tag it home", "tag this note home", "pin it", "delete it", "add buy milk to it"])
def test_it_is_the_one_attached_note_and_the_act_gets_its_card(client, session, said):
    """L-chat-960: an act said with a note attached answered "Tag note home is one of the app's own tools", no card."""
    made = manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    for history in ([], _framed(made.id)):
        events = _ask(client, said, history=history, note_ids=[other.id])
        assert _ids(_card(events)) == {other.id}, events["text"]
        assert "own tools" not in events["text"], events["text"]


def test_an_act_that_names_its_note_by_id_is_done_whatever_is_attached(client, session):
    made = manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    assert _ids(_card(_ask(client, f"tag note {made.id} home", note_ids=[other.id]))) == {made.id}
    assert _ids(_card(_ask(client, f"tag note {other.id} home", note_ids=[other.id]))) == {other.id}


def test_it_in_a_question_is_the_attached_note_not_the_answer_before(client, session):
    made = manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    history = [{"question": "when is the plumber coming", "answer": "On Tuesday.", "frame": {"note_ids": [made.id], "subject": "plumber"}}]
    for said in ("what is it about", "summarise it"):
        text = _ask(client, said, history=history, note_ids=[other.id])["text"]
        assert "March" in text and "plumber" not in text.lower(), text


def test_with_several_notes_attached_it_names_none_of_them(client, session):
    one = manager.create_entry(session, "The plumber is coming on tuesday")
    two = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    assert frame_refs.note_act(session, "tag it home", [], [one.id, two.id], NOW) is None


def test_summarise_this_keeps_its_attached_note(client, session):
    """ "Summarise this" reads the attached note as it is: written as an act by id, the attachment was dropped (L228)."""
    manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    assert "March" in _ask(client, "summarise this", note_ids=[other.id])["text"]


def test_a_sentence_that_names_its_own_note_stands_alone(client, session):
    made = manager.create_entry(session, "The plumber is coming on tuesday")
    other = manager.create_entry(session, "# Boiler\n\nService due in March.")
    session.commit()
    card = _card(_ask(client, "tag the boiler note home", history=_framed(made.id)))
    assert _ids(card) == {other.id}


def test_a_question_is_not_bound_as_an_act(session):
    assert frame_refs.note_it("what is it about", 1, NOW) is None
    assert frame_refs.note_it("remember that the plumber is late", 1, NOW) is None
    assert frame_refs.note_it("tag it home", None, NOW) is None
    assert frame_refs.note_it("add buy this to it", 1, NOW) == "add buy this to note 1"
    assert frame_refs.framed_note(_framed(1)) == 1
    assert frame_refs.framed_note([{"question": "q", "answer": "a"}]) is None
    assert frame_refs.framed_note([{"question": "q", "answer": "a", "frame": {"note_ids": [1, 2]}}]) is None
    assert frame_refs.framed_note([{"question": "q", "answer": "a", "frame": {"note_ids": [1], "refs": [{"kind": "reminder", "id": 2}]}}]) is None


# --- the page echoes what Confirm made -------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_sends_what_confirm_made_as_the_turns_frame():
    """`chatHistoryToSend.settle` keeps the run's `made`; the next send carries it as that turn's frame."""
    source = frontend_text("answer-kit.js")
    send = re.search(r"^(\s*)function chatHistoryToSend\(\) \{\n.*?\n\1\}\n", source, re.S | re.M).group(0)
    settle = re.search(r"^(\s*)chatHistoryToSend\.settle = .*?\n\1\};\n", source, re.S | re.M).group(0)
    script = f"""
const $ = () => ({{ querySelectorAll: () => [] }});
const chatConv = {{ id: null, turns: [{{ question: "new note: x", answer: "Next.", frame: {{ note_ids: [1], subject: "old" }} }}] }};
const chatSummary = null, MAX_CLIENT_HISTORY = 20, askSettled = () => {{}};
{send}
{settle}
const card = {{ closest: () => ({{ turnIndex: 0 }}) }};
chatHistoryToSend.settle(card, {{ label: "Make a new note" }}, "done", {{ made: {{ note_ids: [7], refs: [] }} }});
process.stdout.write(JSON.stringify(chatHistoryToSend()));
"""
    sent = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert sent == [{"question": "new note: x", "answer": "Next.", "frame": {"note_ids": [7], "refs": []}, "done_act": "Make a new note"}]
