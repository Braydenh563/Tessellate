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
