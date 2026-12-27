"""L-chat-2234: follow-ons and ordinals over the last answer (audit-1221 C-13, C-14)."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager


def _turn(client, question: str, history: list | None = None) -> tuple[str, dict | None]:
    body = {"question": question, "history": history or [], "notes_only": True, "answer_from": "notes"}
    text, frame = [], None
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event["type"] == "answer":
                    text.append(event["delta"])
                elif event["type"] == "frame":
                    frame = event["frame"]
    return "".join(text), frame


def _two_turns(client, first: str, second: str) -> tuple[str, str]:
    one, frame = _turn(client, first)
    turn = {"question": first, "answer": one, **({"frame": frame} if frame else {})}
    two, _ = _turn(client, second, [turn])
    return one, two


def test_birthday_follow_on_keeps_the_person(ai_client, session):
    manager.create_entry(session, "# Mum\n\nMum's birthday is 3 March.")
    manager.create_entry(session, "# Dad\n\nDad's birthday is 9 June.")
    session.commit()
    _, two = _two_turns(ai_client, "tell me about Dad", "what about his birthday")
    assert "9 june" in two.lower() and "3 march" not in two.lower(), two


def test_open_it_after_a_compare_has_a_body(ai_client, session):
    manager.create_entry(session, "# Alpha plan\n\nShip in May.")
    manager.create_entry(session, "# Beta plan\n\nShip in June.")
    session.commit()
    _, two = _two_turns(ai_client, "compare alpha plan and beta plan", "open it")
    assert two.strip(), "empty body"


def test_how_much_is_left_is_not_the_word_left(ai_client, session):
    manager.create_entry(session, "# Budget\n\nTotal 500, spent 320, left 180.\n\nMy left shoe is lost.")
    session.commit()
    _, two = _two_turns(ai_client, "tell me about the budget", "how much is left")
    assert "180" in two, two


def test_ordinal_over_the_last_list_picks_that_note(ai_client, session):
    for title, body in (("Dentist visit", "Cleaning at 3pm."), ("Dentist invoice", "Paid 80 euros."), ("Dentist notes", "Floss more.")):
        manager.create_entry(session, f"# {title}\n\n{body}")
    session.commit()
    _, two = _two_turns(ai_client, "what notes do I have about dentist", "what does the second one say")
    assert any(w in two.lower() for w in ("cleaning", "paid", "floss")), two
    assert "dentist" in two.lower() or two.strip()


@pytest.mark.parametrize(("first", "second", "wanted", "never"), [
    ("can Maya eat the noodles?", "how much did I spend?", "$165", "Maya"),
    ("is Maya allergic to anything?", "how much have I spent?", "$165", "Maya"),
    ("can Maya eat the noodles?", "what do I still need to pack?", "torch", "Maya"),
    ("can Maya eat the noodles?", "what's left to pack?", "torch", "Maya"),
    #: No note knows Lena, so the question is all there is to follow, and it asked after a person.
    ("who is Lena?", "what do I still need to pack?", "torch", "Lena"),
    ("tell me about the ski trip", "how much did I spend?", "$90", "$120"),
])
def test_what_the_last_note_has_nothing_of_is_asked_of_the_notebook(ai_client, session, first, second, wanted, never):
    """L-chat-7963: "how much did I spend?" after a question about a person was asked of that person's note, and said "no
    amounts spent on about Maya eat the noodles". A note with amounts of its own is still the one meant."""
    for text in ("Maya is allergic to peanuts, she can't eat the noodles.", "Spent $45 on groceries on Monday.", "Bought new boots for $120 last week.",
                 "# Camping packing list\n\n- [x] tent\n- [ ] torch"):
        manager.create_entry(session, text)
    if "ski" in first:
        manager.create_entry(session, "# Ski trip\n\nSpent $90 on the ski trip passes.")
    session.commit()
    _, two = _two_turns(ai_client, first, second)
    assert wanted.lower() in two.lower() and never not in two, two
