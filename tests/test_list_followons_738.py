"""L-chat-738: ordinals and "which" over the last answer's items, when it named no note.

"what are my job applications" answers with one fact and an **Also:** line; "and the second one?"
was read as "the second item in Also:", a section label taken for a note's name.
"""

from __future__ import annotations

from tessellate.ai import composer_dialogue, composer_follow_rank

ANSWER = (
    "You applied to PwC on 3 December, from your Job applications note.\n\n"
    "**Also:** You applied to Deloitte on 5 December. KPMG applications close on 15 January."
)
TURN = [{"question": "what are my job applications", "answer": ANSWER}]


def test_a_section_label_is_no_note_name():
    assert composer_dialogue._named_notes(ANSWER) == []
    assert composer_dialogue._named_notes("**Gym routine** and **Golf spending**\n\n**Also:** more") == ["Gym routine", "Golf spending"]


def test_the_answer_s_items_are_its_sentences_with_a_name():
    assert composer_follow_rank.items_said(ANSWER) == ["PwC", "Deloitte", "KPMG"]
    assert composer_follow_rank.items_said("You have nothing due today.") == []


def test_an_ordinal_picks_the_item_the_answer_said():
    got = composer_dialogue.follow_on("and the second one?", TURN)
    assert got is not None and got.kind == "ordinal" and "Deloitte" in got.question and "Also" not in got.question, got
    last = composer_dialogue.follow_on("what about the last one", TURN)
    assert last is not None and "KPMG" in last.question, last


def test_the_second_one_is_answered_with_its_item(client, session, monkeypatch):
    from tests import _owner_asks
    from tests._clock import pin_clock

    pin_clock(monkeypatch, _owner_asks.NOW)
    row, text = _owner_asks.ask_one(client, session, "and the second one?")
    assert _owner_asks.right(row, text), text
