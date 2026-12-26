"""L-chat-700: every offer the composer makes is doable.

The "pick up" line carries chips (Open it, Go through it, Not now); "yes", "sure", "ok" or "go on" as the next turn
runs the offer; "Go through it" walks the note's open items one at a time with Done, Skip and Edit; and the offer is
never made on an answer about something else (the owner, 2026-12-16: a friend question closed on an unrelated note)."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

SCREEN = {"tab": "notes", "actions": ["Cleared a box"]}
CHIPS = ["Open it", "Go through it", "Not now"]
WALK = ["Done", "Skip", "Edit"]
DENTIST = "# Dentist\n\nCheck-up booked for the 21st.\n\n- [ ] Ask about the night guard\n- [ ] Book the x-ray\n- [x] Pay the deposit\n- [ ] Bring the referral"


def _stream(client, question, **body):
    with client.stream("POST", "/chat/stream", json={"question": question, **body}) as response:
        assert response.status_code == 200
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events) -> str:
    return "".join(e["delta"] for e in events if e["type"] == "answer")


def _asks(events) -> list[str]:
    out: list[str] = []
    for e in events:
        if e["type"] == "grounding":
            out += e.get("next") or []
        if e["type"] == "offer":
            out += (e["offer"] or {}).get("asks") or []
    return out


def _frame(events) -> dict:
    return next((e["frame"] for e in reversed(events) if e["type"] == "frame"), {})


@pytest.fixture
def dentist(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    note = manager.create_entry(session, DENTIST)
    manager.create_entry(session, "# Golf\n\nMy handicap is 24. Lesson with Sam on 22 December at 4pm.")
    session.commit()
    return note.id


def _offered(client, note_id):
    """The turn that makes the offer: the answer's history entry as the page sends it back."""
    events = _stream(client, "when is the check-up", open_note_id=note_id, screen=SCREEN)
    return events, [{"question": "when is the check-up", "answer": _said(events), "frame": _frame(events)}]


def test_the_pick_up_offer_carries_its_three_chips(client, dentist):
    events, _ = _offered(client, dentist)
    tip = "".join(e["text"] for e in events if e["type"] == "tip")
    assert "“Dentist”" in tip
    assert all(chip in _asks(events) for chip in CHIPS), _asks(events)
    assert _frame(events).get("pickup") == {"note_id": dentist}


@pytest.mark.parametrize("yes", ["yes", "sure", "ok", "go on"])
def test_a_yes_after_the_offer_goes_through_the_note(client, dentist, yes):
    _, history = _offered(client, dentist)
    events = _stream(client, yes, history=history, open_note_id=dentist, screen=SCREEN)
    said = _said(events)
    assert "1 of 3" in said and "Ask about the night guard" in said, said
    assert [a for a in _asks(events) if a in WALK] == WALK
    assert _frame(events)["walk"]["note_id"] == dentist


def test_go_through_it_chip_starts_the_same_walk(client, dentist):
    _, history = _offered(client, dentist)
    assert "1 of 3" in _said(_stream(client, "Go through it", history=history, open_note_id=dentist, screen=SCREEN))


def test_not_now_leaves_the_note_alone(client, dentist):
    _, history = _offered(client, dentist)
    events = _stream(client, "Not now", history=history, open_note_id=dentist, screen=SCREEN)
    assert "1 of 3" not in _said(events) and "Dentist" in _said(events)
    assert "pickup" not in _frame(events)


def _walk_from(client, note_id):
    _, history = _offered(client, note_id)
    first = _stream(client, "yes", history=history, open_note_id=note_id, screen=SCREEN)
    return [{"question": "yes", "answer": _said(first), "frame": _frame(first)}]


def test_skip_moves_to_the_next_item_and_the_end_says_so(client, dentist):
    history = _walk_from(client, dentist)
    second = _stream(client, "Skip", history=history, open_note_id=dentist)
    assert "2 of 3" in _said(second) and "Book the x-ray" in _said(second)
    history = [{"question": "Skip", "answer": _said(second), "frame": _frame(second)}]
    third = _stream(client, "Skip", history=history, open_note_id=dentist)
    history = [{"question": "Skip", "answer": _said(third), "frame": _frame(third)}]
    last = _stream(client, "Skip", history=history, open_note_id=dentist)
    assert "last open item" in _said(last), _said(last)


def test_done_ticks_the_item_with_undo_and_shows_the_next(client, session, dentist):
    history = _walk_from(client, dentist)
    events = _stream(client, "Done", history=history, open_note_id=dentist)
    assert any(e["type"] == "act" and e.get("done") and e.get("undo") for e in events), events
    session.expire_all()
    assert "- [x] Ask about the night guard" in manager.get_entry(session, dentist).content
    assert "1 of 2" in _said(events) and "Book the x-ray" in _said(events)


def test_edit_asks_for_the_wording_then_rewrites_the_item(client, session, dentist):
    history = _walk_from(client, dentist)
    asked = _stream(client, "Edit", history=history, open_note_id=dentist)
    assert "instead" in _said(asked)
    history = [{"question": "Edit", "answer": _said(asked), "frame": _frame(asked)}]
    done = _stream(client, "Ask about the night guard and the retainer", history=history, open_note_id=dentist)
    session.expire_all()
    content = manager.get_entry(session, dentist).content
    assert "- [ ] Ask about the night guard and the retainer" in content and "- [ ] Book the x-ray" in content
    assert any(e["type"] == "act" and e.get("undo") for e in done)


def test_a_note_with_no_open_items_says_so(client, session, dentist, monkeypatch):
    plain = manager.create_entry(session, "# Notes on the gym\n\nPull, push, legs.")
    session.commit()
    events = _stream(client, "go through “Notes on the gym”", open_note_id=plain.id)
    assert "no open items" in _said(events)


def test_no_pick_up_on_an_answer_about_something_else(client, dentist):
    events = _stream(client, "what is my handicap", open_note_id=dentist, screen=SCREEN)
    assert "24" in _said(events)
    assert not [e for e in events if e["type"] == "tip" and "Dentist" in e["text"]]
    assert not any(chip in _asks(events) for chip in CHIPS) and "pickup" not in _frame(events)


def test_a_that_in_the_question_does_not_make_it_about_the_open_note(client, dentist):
    events = _stream(client, "when is that lesson with Sam", open_note_id=dentist, screen=SCREEN)
    assert "Sam" in _said(events)
    assert not [e for e in events if e["type"] == "tip" and "Dentist" in e["text"]]


@pytest.mark.parametrize("greeting", ["hello", "what's next"])
def test_a_greeting_or_whats_next_is_where_the_offer_belongs(client, dentist, greeting):
    events = _stream(client, greeting, open_note_id=dentist, screen=SCREEN)
    said = _said(events) + "".join(e["text"] for e in events if e["type"] == "tip")
    assert "Dentist" in said
    assert all(chip in _asks(events) for chip in CHIPS), (_asks(events), events)


def test_open_it_after_the_offer_is_the_open_act_on_that_note(client, dentist):
    _, history = _offered(client, dentist)
    events = _stream(client, "Open it", history=history, open_note_id=dentist, screen=SCREEN)
    assert "Dentist" in _said(events) or any(e["type"] in ("navigate", "open", "act") for e in events), events


def test_a_frame_that_is_not_ours_is_dropped_at_the_door():
    from tessellate.entry.schemas import TurnFrame

    frame = TurnFrame(pickup={"note_id": "7", "x": 1}, walk={"note_id": 3, "skip": -1, "editing": "yes"})
    assert frame.pickup == {} and frame.walk == {"note_id": 3}


PLAIN = "# Errands\n\nThings for the weekend.\n\n- Post the parcel\n- Buy stamps\n- Call Sam"


def test_a_plain_bullet_list_is_walked_item_by_item(client, session, monkeypatch):
    """L-chat-1603: a note with bullets and no checkboxes has items to go through, and Done ticks the line."""
    pin_clock(monkeypatch, SUITE_NOW)
    note = manager.create_entry(session, PLAIN)
    session.commit()
    first = _stream(client, "go through it", history=[{"question": "hi", "answer": "hello", "frame": {"pickup": {"note_id": note.id}}}], open_note_id=note.id, screen=SCREEN)
    assert "Open item 1 of 3" in _said(first) and "Post the parcel" in _said(first), _said(first)
    done = _stream(client, "done", history=[{"question": "go through it", "answer": _said(first), "frame": _frame(first)}], open_note_id=note.id, screen=SCREEN)
    session.expire_all()
    assert "- [x] Post the parcel" in session.get(type(note), note.id).content
    assert "Buy stamps" in _said(done)


def test_a_hello_with_a_model_up_carries_the_pick_up_offer_too(request, session, monkeypatch):
    """L-chat-1671: a bare hello costs no model round, so it never reached `greeting_events`; the offer belongs to it as it
    does with no model."""
    request.getfixturevalue("fake_ollama")
    request.getfixturevalue("fake_embeddings")
    client = request.getfixturevalue("ai_client")
    pin_clock(monkeypatch, SUITE_NOW)
    note = manager.create_entry(session, DENTIST)
    session.commit()
    events = _stream(client, "hello", open_note_id=note.id, screen=SCREEN)
    tip = "".join(e["text"] for e in events if e["type"] == "tip")
    assert "“Dentist”" in tip, [e["type"] for e in events]
    assert all(chip in _asks(events) for chip in CHIPS), _asks(events)
    assert _frame(events).get("pickup") == {"note_id": note.id}
