"""Source text: the last test reads the writers for a day said with no name, a sentence no one question reaches.

An answer names a note by its title or its first words, never by its day alone, and the name opens it (L-chat-8504).

"which note did I link to the IT one?" was asked of an answer that said "your note of December 26": a day is no name.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from tessellate.ai import cite_marks, composer, composer_digest
from tessellate.core import deps
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock

#: December, so the notes' "2 February" and "26 January" are both ahead (the stored days read a bare day as the nearest).
NOW = SUITE_NOW.replace(month=12, day=27)
SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
#: "your note of {day}", "a note from 3 May": a note called by nothing but when it was written.
BY_DAY = re.compile(r"\b(?:your|an?|the|older|earlier|one) (?:note|entry) (?:of|from) (?:\d{1,2} [A-Z][a-z]+|(?:January|February|March|April|May|June|July|August|September|October|November|December) \d)", re.I)

NOTES = (
    (15, "Harlow\nLaunch is 2 February, with Priya and Sam."),
    (1, "Priya rang, launch has to be 26 January now, the clinic opens a second room."),
    (14, "Got the IT support ticket sorted, the laptop needed a new charger"),
    (13, "wifi drops in the study every evening, router is old"),
    (40, "My passport number is 123456789 and I was born in 1994"),
    (20, "My favourite tea is lapsang"),
    (10, "Renewed the library membership at the front desk"),
    (12, "# Errands\n- [ ] Renew library membership\n- [ ] call mum"),
    (60, "Rent is £590 a month"),
    (3, "Rent is now £640 a month"),
    (4, "Sam's IT class moved to room 12. Bring a laptop."),
)


def answer_text(response) -> str:
    said = ""
    for line in response.text.splitlines():
        line = line.removeprefix("data: ").strip()
        event = json.loads(line) if line.startswith("{") else {}
        said = event.get("text") or said if event.get("type") == "replace" else said + (event.get("delta") or "") * (event.get("type") == "answer")
    return said


@pytest.fixture()
def ask(client, monkeypatch):
    pin_clock(monkeypatch, NOW)
    ids = [client.post("/entries", json={"content": text}).json()["id"] for _ago, text in NOTES]
    with deps.get_db().session() as session:
        for made, (ago, _text) in zip(ids, NOTES, strict=True):
            session.get(Entry, made).created_at = NOW - timedelta(days=ago)
        session.commit()
    client.post(f"/entries/{ids[2]}/links", json={"target_id": ids[3], "reason": "both are about IT at home"})
    client.post(f"/entries/{ids[0]}/links", json={"target_id": ids[7], "reason": ""})

    def say(question: str) -> str:
        return answer_text(client.post("/chat/stream", json={"question": question}))

    return say


@pytest.mark.parametrize("question", [
    "how old am I?", "what is my favourite tea?", "did I renew the library membership?", "what is on my errands list?",
    "when is the launch?", "has the launch date changed?", "what contradicts in my notes?", "how much is rent?",
    "where did I write about lapsang?", "where did I write about the router?", "did I write about the router?",
])
def test_every_answer_that_names_a_note_names_it_by_its_words_and_opens_it(ask, question):
    said = ask(question)
    assert "](#/notes/" in said, said
    assert not BY_DAY.search(said), said


def test_the_note_linked_to_the_it_one_is_named_and_opens(ask):
    for question in ("which note did I link to the IT one?", "what did I link the IT note to?", "what have I linked to my IT support note?"):
        said = ask(question)
        assert "wifi drops in the study every evening" in said and "](#/notes/" in said and "both are about IT at home" in said, said


def test_a_link_with_no_reason_and_a_note_with_no_link_are_said_plainly(ask):
    assert "Errands" in ask("what is Harlow linked to?")
    assert "Nothing is linked to" in ask("what have I linked to the lapsang note?")


@pytest.mark.parametrize("question", ["what do I know about IT", "tell me about my IT notes", "notes about IT", "What have I written about IT?"])
def test_a_name_that_is_a_small_word_in_lower_case_is_looked_for_as_typed(ask, question):
    said = ask(question)
    assert "IT class" in said and "IT support" in said and "lapsang" not in said and "passport" not in said, said


def test_it_in_lower_case_is_still_no_name(ask):
    assert "IT class" not in ask("what do I know about it")


def test_a_note_is_said_by_its_title_its_first_words_or_the_quote_that_is_its_name():
    day = SUITE_NOW.date().replace(year=2026, month=12, day=11)
    titled, bare = {"id": 3, "content": "Harlow\nLaunch is 2 February."}, {"id": 4, "content": "Paid the phone bill"}
    assert cite_marks.named(titled, day, day.replace(day=26)) == "your [Harlow](#/notes/3) note of 11 December"
    assert cite_marks.says(bare, "Paid the phone bill", day, day.replace(day=26)) == "[“Paid the phone bill”](#/notes/4), on 11 December"
    long = {"id": 5, "content": "Dentist said to floss more and come back in six months"}
    assert cite_marks.named(long, day, day.replace(day=26)) == "your note [“Dentist said to floss more and…”](#/notes/5) of 11 December"


def test_no_writer_calls_a_note_by_its_day_alone():
    """Every sentence the code holds: "note of {day}" or "note from {day}" with no name before the day."""
    alone = re.compile(r"\b[Nn]otes? (?:of|from) (?:\{(?:_?day|day_said|when|new_day|old_day)\b|['\"] ?\+ ?_?day)")
    held = [f"{path.name}:{n}" for path in sorted([*SRC.glob("ai/*.py"), *SRC.glob("api/*.py")])
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if alone.search(line) and '"""' not in line]
    assert held == []


def test_the_latest_on_a_named_thing_is_the_note_that_moved_it(ask):
    """The later note does not say Harlow; it moved the launch of the note headed Harlow."""
    said = ask("what's the latest on Harlow?")
    assert "26 January" in said and "](#/notes/" in said


def test_a_name_an_answer_says_opens_its_note_whichever_writer_said_it():
    harlow, two = {"id": 3, "content": "Harlow\nLaunch is 2 February."}, [{"id": i, "content": "Gym\nLegs."} for i in (4, 5)]
    assert cite_marks.opened("2 February, from your Harlow note.", [harlow]) == "2 February, from your [Harlow](#/notes/3) note."
    already = "In your [Harlow](#/notes/3) note, and your Harlow note again."
    assert cite_marks.opened(already, [harlow]) == already
    assert cite_marks.opened("From your Gym note.", two) == "From your Gym note."


@pytest.mark.parametrize("question", ["when did I start Spanish practice?", "when did I start learning Spanish?", "how long have I been practising Spanish?"])
def test_the_day_a_streak_began_is_worked_out_however_it_is_asked(question):
    note = {"id": 1, "content": "Did 42 days in a row of Spanish practice", "created_at": "2026-12-18T10:00:00"}
    said = composer_digest.answer(question, [note], today=date(2026, 12, 27))
    assert said["text"] == "About 7 November: [“Did 42 days in a row of Spanish practice”](#/notes/1), on 18 December."
    told = {"id": 2, "content": "Started Spanish on 1 November", "created_at": "2026-11-02T10:00:00"}
    assert "About 7 November" not in (composer_digest.answer(question, [note, told], today=date(2026, 12, 27)) or {"text": ""})["text"]


def test_a_line_that_opens_with_the_day_does_not_close_with_it():
    note = {"id": 1, "content": "Did 42 days in a row of Spanish practice", "created_at": "2026-12-18T10:00:00"}
    assert composer.compose("when did I start the Spanish course?", [note], today=date(2026, 12, 27))["text"].count("18 December") == 1
