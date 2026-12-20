"""A where, who or how much question leads with the typed span of the sentence that holds it (L-chat-936).

"How much did the flights cost" was sent to web search, "who do I pay rent to" was told no note gives a
price, "where did I buy the bike" was told the notes do not say where, and "who is my lecturer" led with
the lecture room. The question is now read into its slot and what it is about (`ai/ask_slot.py`), and the
answer leads with the recogniser's span of that type from the sentence that holds those words, cited. A
question no sentence fills is left to the readers as before; with a model up the answer is the same
(CHAT_PLAN decision 75).

No model unless a test says so; the clock is fixed at Saturday 19 December 2026, 09:00.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import ask_slot, composer
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_frame_1110 import _ask

NOW = datetime(2026, 12, 19, 9, 0)
NOTES = {
    "japan": "# Japan trip\n\nFlying to Tokyo on 3 February with Jess. Flights cost 1,280 return with Qantas.",
    "dad": "# Dad\n\nDad's flight lands on 23 December at 6:15pm at terminal 2. Flight QF128 from Hong Kong.",
    "bike": "# Bike\n\nBought the Trek bike from Cycle World for 950 on 2 November. The lock code is 4821.",
    "golf": "# Golf\n\nMy handicap is 24. Played Northbridge on 12 December and shot 98.",
    "rent": "# Rent\n\nRent is 320 a week, paid to Ray White on Fridays. The lease ends on 30 June. Bond was 1,280.",
    "roster": "# Cafe roster\n\nI work at Bean Scene on Tuesdays and Saturdays from 7am to 3pm. Pay is 29.50 an hour.",
    "outline": "# ACC2100 unit outline\n\nLectures are on Mondays in lecture room S3. The lecturer is Dr Helen Marsh.",
    "concert": "# Concert\n\nGang of Youths at the Enmore Theatre on 27 March at 8pm. Tickets cost 95 each. Going with Tom.",
    "owed": "# Money owed\n\nTom owes me 50 for the concert tickets. I owe Priya 20 for lunch.",
    "vet": "# Vet\n\nMilo's vaccination is due on 20 February at Paws Vet. Milo is my cat. He weighs 5 kg.",
    "intern": "# Internship\n\nSummer internship at Macquarie starts on 4 January. The office is at 50 Martin Place.",
    "savings": "# Savings\n\nI have 6,200 in savings. Goal is 10,000 by December 2027.",
    "passport": "# Passport\n\nMy passport expires on 14 July 2027. It is in the top drawer of my desk.",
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


LEADS = [
    # an amount is the number the sentence prices, with its period; never a name's number, never a debt
    ("how much did the flights cost", "japan", "1,280: “Flights cost 1,280 return with Qantas”"),
    ("how much did the bike cost", "bike", "950: “Bought the Trek bike"),
    ("how much do I get paid an hour", "roster", "29.50 an hour: “Pay is 29.50 an hour”"),
    ("how much are the concert tickets", "concert", "95: “Tickets cost 95 each”"),
    ("how much does milo weigh", "vet", "5 kg: “He weighs 5 kg”"),
    ("how much do I have in savings", "savings", "6,200: “You have 6,200 in savings”"),
    ("how much is my rent", "rent", "320 a week: “Rent is 320 a week"),
    # where a thing was bought or done: the seller after "from", or the name the asked verb was done to
    ("where did I buy the bike", "bike", "Cycle World: “"),
    ("where did I play golf", "golf", "Northbridge: “Played Northbridge"),
    # a person is the recogniser's, or the firm something is handed to
    ("who is my lecturer", "outline", "Helen Marsh: “The lecturer is Dr Helen Marsh”"),
    ("who am I going to the concert with", "concert", "Tom: “Going with Tom”"),
    ("who do I pay rent to", "rent", "Ray White: “"),
    ("who do I owe money", "owed", "Priya: “You owe Priya 20 for lunch”"),
]


@pytest.mark.parametrize(("question", "key", "lead"), LEADS)
def test_the_answer_leads_with_the_typed_span_and_cites_its_note(client, ids, question, key, lead):
    got = _ask(client, question, [])
    assert _lead(got["text"]).startswith(lead), got["text"]
    assert f"(#/notes/{ids[key]})" in _lead(got["text"])
    assert got["frame"]["note_ids"][0] == ids[key]


@pytest.mark.parametrize("question", ["how much did the flights cost", "who is my lecturer", "where did I buy the bike"])
def test_with_a_model_up_the_answer_is_the_same(client, ids, fake_ollama, question):
    alone = _ask(client, question, [])["text"]
    fake_ollama.running = True
    assert _ask(client, question, [])["text"] == alone


@pytest.mark.parametrize(
    "question",
    ["where is it", "how much did I spend on coffee", "how much is that a month", "where are my notes", "where is the settings page",
     "how much do I have left this week", "who are you", "where do I find the bin", "what is my rent", "how many notes do I have",
     "who is Sam", "how much did I pay the plumber", "where is book club", "where does Jonas climb"],
)
def test_a_question_another_reader_owns_is_not_read_as_a_slot(question):
    assert ask_slot.read(question, NOW, composer._words) is None


@pytest.mark.parametrize("question", ["where did I buy the umbrella", "how much does jess earn", "who is my plumber", "how much is the terminal", "how much is the trip"])
def test_a_slot_no_sentence_fills_is_left_to_the_other_readers(session, ids, question):
    assert ask_slot.said(session, question, NOW, composer._words) is None
