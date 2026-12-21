"""L-chat-980: the 200-question set's misses, each read by its cause.

The digest's lead takes the sentence that says the ask's verb in its tense ("Karen asked me to send
the roster", not "Ask Karen two weeks ahead") and a "her" of the question is not a word the note must
hold; "She wants" in "Mum's birthday" is Mum's; "Milo is my cat" says who Milo is; one date in June is
said whole; "what is my cheapest subscription" ranks the note's bare figures; "is Netflix more than
Spotify" says yes or no with both figures; "what does the mid sem cover" says what it covers; "the
passport number is PA4471902" holds a passport number; and "when is the STAT1070 final" is not
answered by the ACC2100 final.
"""

from __future__ import annotations

import pytest

from tests import _ask_set
from tests._clock import pin_clock

ASKS = [
    ("what did karen ask me to do", "roster"),
    ("what does mum want for her birthday", "Mum wants the blue Le Creuset pot"),
    ("who is milo", "cat"),
    ("which exam is in june", "final exam"),
    ("what is my cheapest subscription", "iCloud is 4.50 a month, the cheapest"),
    ("what is my most expensive subscription", "Netflix is 17 a month"),
    ("is netflix more than spotify", "Yes: Netflix is 17 a month; Spotify is 12 a month."),
    ("is icloud more than spotify", "No:"),
    ("which was my faster run", "17 December: 5 km in 26 minutes"),
    ("what does the mid sem cover", "The mid sem covers weeks 1 to 6."),
    ("what is my passport number", "PA4471902"),
    ("when is the stat1070 final", "Your STAT1070 notes say nothing about the final."),
    ("when is tom's birthday", "Your notes don't say when Tom's birthday is."),
    ("who is my dentist's receptionist", "Your notes don't say who your dentist's receptionist is."),
    ("when is mum's birthday", "9 March"),
]


@pytest.fixture
def seeded(client, session, monkeypatch):
    pin_clock(monkeypatch, _ask_set.NOW)
    from tessellate.entry import manager

    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    return client


def test_each_miss_now_leads_with_its_answer(seeded):
    wrong = []
    for ask, want in ASKS:
        lead = _ask_set.lead(_ask_set._ask(seeded, ask, [])["text"])  # noqa: SLF001
        if want not in lead:
            wrong.append(f"{ask} -> {lead}")
    assert not wrong, "\n".join(wrong)


def test_a_code_the_lead_note_holds_is_answered_as_before(seeded):
    assert "18 June" in _ask_set.lead(_ask_set._ask(seeded, "when is the acc2100 final", [])["text"])  # noqa: SLF001


def _frame_turn(client, ask: str) -> dict:
    got = _ask_set._ask(client, ask, [])  # noqa: SLF001
    return {"question": ask, "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})}


@pytest.mark.parametrize(("first", "then", "want"), [
    ("when is my dentist appointment", "how much will it cost", "180: “Check-up costs 180”"),
    ("where am I staying in tokyo", "for how long", "For 9 nights:"),
])
def test_a_follow_up_reads_the_framed_note(seeded, first, then, want):
    """"How much will it cost" is the framed subject's price; "for how long" the span its sentence gives."""
    lead = _ask_set.lead(_ask_set._ask(seeded, then, [_frame_turn(seeded, first)])["text"])  # noqa: SLF001
    assert want in lead


def test_a_title_alone_prices_only_the_framed_subject(seeded, session):
    """"Check-up costs 180" is the framed Dentist note's price; unframed, or two priced lines under one title, it is not."""
    from datetime import datetime

    from tessellate.ai import ask_slot, composer
    from tessellate.entry import manager

    manager.create_entry(session, "# Kitchen reno\n\nBench top costs 900. Tap costs 240.")
    session.commit()
    now, words = datetime(2026, 12, 19, 9), composer._words  # noqa: SLF001
    assert ask_slot.said(session, "how much will the dentist appointment cost", now, words, framed=True)[0].startswith("180:")
    assert ask_slot.said(session, "how much will the dentist appointment cost", now, words) is None
    assert ask_slot.said(session, "how much will the kitchen reno cost", now, words, framed=True) is None
