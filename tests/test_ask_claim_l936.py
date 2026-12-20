"""A yes or no question gets its verdict first, then the sentence that settles it (L-chat-936).

"Is the mid sem in the sports hall" led with the sentence and left the judging to the reader; "is the final
exam in the sports hall" quoted the mid sem's hall; "do I owe Tom" quoted "Tom owes me". The question is now
read into a claim (`ai/ask_claim.py`) and judged against the one sentence that speaks to it: yes when the
sentence holds the claim, no when it fills the asked slot another way, and no verdict at all when no
sentence does either (the turn then goes to the readers as before). With a model up the answer is the same
(CHAT_PLAN decision 75).

No model unless a test says so; the clock is fixed at Saturday 19 December 2026, 09:00.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import ask_claim, composer
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_frame_1110 import _ask

NOW = datetime(2026, 12, 19, 9, 0)
NOTES = {
    "mid": "# Mid sem\n\nACC2100 mid sem exam is on 14 April at 2pm in the sports hall. It covers weeks 1 to 6. Bring a calculator.",
    "final": "# Final exam\n\nACC2100 final exam is on 18 June at 9am in the exhibition hall. It covers the whole unit.",
    "roster": "# Cafe roster\n\nI work at Bean Scene on Tuesdays and Saturdays from 7am to 3pm. Pay is 29.50 an hour.",
    "owed": "# Money owed\n\nTom owes me 50 for the concert tickets. I owe Priya 20 for lunch.",
    "vet": "# Vet\n\nMilo's vaccination is due on 20 February at Paws Vet. Milo is my cat. He weighs 5 kg.",
    "japan": "# Japan trip\n\nFlying to Tokyo on 3 February with Jess. Flights cost 1,280 return with Qantas.",
    "concert": "# Concert\n\nGang of Youths at the Enmore Theatre on 27 March at 8pm. Going with Tom.",
    "dentist": "# Dentist\n\nDentist appointment with Dr Patel on 8 January at 10:30am at Smile Clinic on King Street. Check-up costs 180.",
    "rent": "# Rent\n\nRent is 320 a week, paid to Ray White on Fridays. The lease ends on 30 June.",
    "passport": "# Passport\n\nMy passport expires on 14 July 2027. It is in the top drawer of my desk.",
    "jobs": "# Job applications\n\nApplied to PwC on 3 December. KPMG applications close on 15 January.",
}


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture
def ids(session) -> dict[str, int]:
    made = {key: manager.create_entry(session, text).id for key, text in NOTES.items()}
    session.commit()
    return made


def _lead(text: str) -> str:
    return text.strip().split("\n", 1)[0]


YES = [
    ("is the mid sem in the sports hall", "mid", "in the sports hall"),
    ("do I need a calculator for the mid sem", "mid", "Bring a calculator"),
    ("do I work on saturdays", "roster", "Tuesdays and Saturdays"),
    ("does tom owe me money", "owed", "Tom owes you 50"),
    ("is milo a cat", "vet", "Milo is your cat"),
    ("is the concert at the enmore", "concert", "Enmore Theatre"),
    ("is the dentist on 8 january", "dentist", "8 January"),
    ("is my rent 320 a week", "rent", "320 a week"),
]
NO = [
    ("is the final exam in the sports hall", "final", "exhibition hall"),
    ("do I work on mondays", "roster", "Tuesdays and Saturdays"),
    ("do I owe tom money", "owed", "Tom owes you 50"),
    ("is milo a dog", "vet", "Milo is your cat"),
    ("am I going to japan with tom", "japan", "with Jess"),
    ("is the dentist on 9 january", "dentist", "8 January"),
    ("is my rent 300 a week", "rent", "320 a week"),
    ("is my passport expired", "passport", "expires on 14 July 2027"),
]


@pytest.mark.parametrize(("question", "key", "quoted"), YES)
def test_a_claim_a_sentence_holds_is_answered_yes_with_that_sentence(client, ids, question, key, quoted):
    got = _ask(client, question, [])
    lead = _lead(got["text"])
    assert lead.startswith("Yes. “") and quoted in lead, lead
    assert f"(#/notes/{ids[key]})" in lead
    assert got["frame"]["note_ids"][0] == ids[key]


@pytest.mark.parametrize(("question", "key", "quoted"), NO)
def test_a_claim_the_sentence_fills_another_way_is_answered_no_with_that_sentence(client, ids, question, key, quoted):
    got = _ask(client, question, [])
    lead = _lead(got["text"])
    assert lead.startswith("No. “") and quoted in lead, lead
    assert f"(#/notes/{ids[key]})" in lead


@pytest.mark.parametrize("question", ["is the mid sem in the sports hall", "do I work on mondays"])
def test_with_a_model_up_the_verdict_is_the_same(client, ids, fake_ollama, question):
    alone = _ask(client, question, [])["text"]
    fake_ollama.running = True
    assert _ask(client, question, [])["text"] == alone


@pytest.mark.parametrize(
    "question",
    ["is it soon", "am I free on friday", "is there anything on tuesday", "is the mid sem before the final exam",
     "is netflix more than spotify", "do I have any notes about golf", "how is the mid sem", "did I apply to pwc"],
)
def test_a_question_another_reader_owns_is_not_read_as_a_claim(question):
    assert ask_claim.read(question, NOW, composer._words) is None


@pytest.mark.parametrize("question", ["is the dentist expensive", "is sarah in my group", "is the mid sem hard", "do I work hard", "is milo vaccinated", "does tom have a phone number", "does tom like concerts"])
def test_a_claim_no_sentence_settles_gets_no_verdict(session, ids, question):
    assert ask_claim.said(session, question, NOW, composer._words) is None


def test_a_record_no_note_holds_is_answered_no_with_the_nearest_line(client, ids):
    # "Did I" stays with the record reader; its "nothing says so" now leads with the verdict too.
    assert _lead(_ask(client, "did I apply to pwc", [])["text"]).startswith("Yes, ")
    lead = _lead(_ask(client, "did I apply to kpmg", [])["text"])
    assert lead.startswith("No note of yours says so.") and "KPMG applications close on 15 January" in lead
