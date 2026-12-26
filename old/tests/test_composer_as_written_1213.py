"""The owner, 2026-12-13 (Ask, no model): "dates and context of when notes were written and what I searched
are off. I was doing that back in november on the [day] but Im not now doing it". Asked "What is the latest
on Uni is done!! :D?", the answer led with a 66% neighbour, said its "Now I am spending the weekend" as
"Now you are spending the weekend", garbled "because of how busy with assignments you have been relaxing",
and dated it "written back in November".

The class: a note's present-tense words are true of the day it was written. Older than a few days they are
said as then, with the exact day ("On 4 November, you wrote that you were ..."); its time words ("now",
"this weekend") go or are re-anchored; a day is named, never "back in November"; the note the question
names by its title leads a "latest on" ask, then what came after it, each with its day. The model reads
the same: every note it is given carries its written day, and its brief says a note's "now" is that day.

Fixed clock: Sunday 13 December 2026 (weeks start on Monday).
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from tessellate.ai import composer_day_said, composer_digest, composer_digest_sentences, composer_stale, librarian
from tessellate.ai.composer_digest_tense import _backshift

TODAY = date(2026, 12, 13)

FITNESS = ("Now I am spending the weekend relaxing and picking up gym properly again since I havent been much in "
           "the last couple weeks because of how busy with assignments I've been relaxing.")
NOTES = [
    {"id": 1, "title": "", "content": FITNESS, "created_at": "2026-11-04T10:00:00", "updated_at": "2026-11-05T10:00:00",
     "tags": ["university", "fitness"], "category": "Fitness"},
    {"id": 2, "title": "Uni is done!! :D", "content": "Uni is done!! :D\n\nJust finished my final assignment on friday at 3:30am but it's done haha!",
     "created_at": "2026-11-03T10:00:00", "tags": ["university"], "category": "Courses & Study"},
]


@pytest.fixture(autouse=True)
def _monday_first(monkeypatch):
    monkeypatch.setattr(composer_day_said, "_week_first", lambda: 0)


def _text(question: str, notes: list[dict] = NOTES) -> str:
    got = composer_digest.answer(question, notes, today=TODAY)
    assert got, question
    return got["text"]


def test_the_owners_ask_leads_with_the_note_it_names():
    said = _text("What is the latest on Uni is done!! :D?")
    uni = said.find("final assignment")
    gym = said.find("spending the weekend")
    assert uni != -1, said
    #: The 66% neighbour never outranks the note named by its title; what came after follows it.
    assert gym == -1 or uni < gym, said


def test_the_owners_ask_says_the_newer_note_as_then():
    said = _text("What is the latest on Uni is done!! :D?")
    assert "Now you are" not in said and "you are spending" not in said, said
    assert "back in November" not in said, said
    if "spending the weekend" in said:
        assert re.search(r"[Oo]n 4 November, you wrote that you were spending the weekend relaxing", said), said


def test_the_named_note_says_the_day_it_mentions():
    """"on friday" in a note written Tuesday 3 November is Friday 30 October (its Mentions chip)."""
    said = _text("What is the latest on Uni is done!! :D?")
    assert "Friday 30 October" in said, said


@pytest.mark.parametrize("question", [
    "what do I know about gym", "what's the latest on gym", "tell me about my weekend", "tell me about the gym",
    "summarise my fitness notes",
])
def test_no_shape_says_an_old_now_as_today(question):
    said = _text(question)
    assert not re.search(r"\b[Nn]ow you (?:are|'re)\b|\byou are spending\b|\byou're spending\b", said), said
    assert "back in November" not in said, said
    assert "4 November" in said, said
    assert "you were spending the weekend relaxing" in said, said


@pytest.mark.parametrize("question", ["what do I know about gym", "What is the latest on Uni is done!! :D?", "summarise my fitness notes"])
def test_the_clauses_stay_grammatical(question):
    said = _text(question)
    assert "assignments you have been relaxing" not in said and "assignments you had been relaxing" not in said, said
    assert "haven't been much" not in said and "havent" not in said, said
    assert "how busy you had been with assignments" in said, said


def test_a_fresh_note_keeps_its_present():
    """Two days old with no time word: still how things stand."""
    notes = [{"id": 1, "title": "", "content": "I'm reading Piranesi and I'm loving it.", "created_at": "2026-12-11T10:00:00",
              "tags": ["books"], "category": "Reading"}]
    said = _text("what am I reading", notes)
    assert "you were reading" not in said and "wrote that" not in said, said


def test_a_standing_taste_is_not_a_moment():
    """"I like golf" from October is a taste, not a moment: never backshifted to "you liked golf"."""
    body = composer_stale.as_then("you like golf and you have a set of irons", date(2026, 10, 2), TODAY, _backshift)
    assert body == "you like golf and you have a set of irons", body


@pytest.mark.parametrize(("body", "written", "said"), [
    ("Now you are spending the weekend relaxing", date(2026, 11, 4), "you were spending the weekend relaxing"),
    ("you're thinking of buying the mouse", date(2026, 11, 20), "you were thinking of buying the mouse"),
    ("you haven't been much in weeks", date(2026, 11, 20), "you hadn't been much in weeks"),
    ("you've been busy", date(2026, 12, 12), "you've been busy"),
])
def test_as_then(body, written, said):
    assert composer_stale.natural(composer_stale.as_then(body, written, TODAY, _backshift)) == said


@pytest.mark.parametrize(("written", "lead"), [
    (date(2026, 11, 4), "on 4 November"),
    (date(2026, 7, 20), "on 20 July"),
    (date(2025, 11, 4), "on 4 November 2025"),
    (date(2026, 12, 4), "on Friday 4 December"),
    (date(2026, 12, 9), "on Wednesday"),
])
def test_a_day_is_named_never_a_month(written, lead):
    """Within the fortnight the weekday is said too; a distant day is its date, never "back in November"."""
    def run() -> str:
        composer_digest_sentences._TODAY.set(TODAY)
        composer_digest_sentences._set_timing("tell me about the gym")
        return composer_digest_sentences._said_day(written, TODAY)

    import contextvars

    said = contextvars.copy_context().run(run)
    assert lead in said and "back in" not in said, said


def test_the_model_reads_the_written_day_and_the_rule():
    """Parity (decision 75), fake transport only: each note the model reads says the day it was written, and
    both briefs say a note's "now" is that day, so a model cannot say "now" for a November note either."""
    note = {"id": 1, "title": "", "content": FITNESS, "written": "Wednesday 4 November 2026"}
    line = librarian._note_line(1, note, [note], "what is the latest on gym")
    assert "(written Wednesday 4 November 2026)" in line
    for brief in (librarian.GROUNDING, librarian.ASK_OVERVIEW):
        assert "as of the day it was written" in brief, brief


READING = [{"id": 1, "title": "", "content": "I am currently reading Dune and loving it. Right now I am on chapter 4.",
            "created_at": "2026-10-20T10:00:00", "category": "Reading", "tags": ["books"]},
           {"id": 2, "title": "Essay", "content": "The essay is due friday. I am working on it now.",
            "created_at": "2026-11-02T10:00:00", "category": "Courses & Study", "tags": ["uni"]}]


@pytest.mark.parametrize(("question", "then"), [("what am I reading", "At the time you were on chapter 4"),
                                                ("what do I know about the essay", "You were working on it.")])
def test_an_also_line_says_its_moment_as_then(question, then):
    """"**Also:** Right now you are on chapter 4" followed a line of 20 October: the same rule."""
    said = composer_digest.answer(question, READING, today=TODAY)["text"]
    assert then in said and not re.search(r"\b(?:you are|now)\b", said, re.I), said


def test_a_fragment_said_then_is_quoted_not_mangled():
    """"much better now" has no subject: never "you wrote that much better"."""
    notes = [{"id": 1, "title": "Sourdough newest", "content": "# Sourdough newest\n\nLatest on sourdough: much better now.",
              "created_at": "2026-11-20T09:00:00", "category": "Hobbies", "tags": []}]
    said = composer_digest.answer("my most recent note on sourdough", notes, today=TODAY)["text"]
    assert "you wrote that much better" not in said and "you wrote “much better now”" in said, said
