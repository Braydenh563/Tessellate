"""Asks a second reader marked down, by class (L-chat-8402): a stretch of days on the calendar, a figure in the
unit asked for, whose job a thing is, the pennies of a split, a misspelling a note settles."""

from __future__ import annotations

import datetime
import json

import pytest

from tessellate.ai import composer_ask, composer_day_spans, composer_follow_general, composer_general, composer_plan, question_noise, typo_context
from tessellate.ai.composer_due_lines import with_subject
from tessellate.ai.composer_study_base import Ctx

NOW = datetime.datetime(2026, 12, 26, 12)
TODAY = NOW.date()
NOTES = [
    "Team\nSam does the backend. Lena is on leave 4-15 January.",
    "Spanish course\nSpanish class Mondays 7pm at the library, starts 11 January. 10 weeks, £120, paid.",
    "Old dentist note\nDentist check-up 7 January at 11am, Smile Studio.",
    "Dentist\nDentist moved: it is now 12 January at 4pm, not 7 January.",
    "Offsite\nManchester offsite is 21-22 January at the Midland Hotel.",
    "Standup\nRelease 3.2 moved from 12 Jan to 19 Jan because the bug is still open.",
    "Yoga\nYoga on Wednesdays at 6pm, starting 20 January.",
]


def _on(first: str, last: str = "") -> list[tuple[str, str]]:
    notes = [{"id": n, "content": text, "created_at": NOW} for n, text in enumerate(NOTES)]
    ctx = Ctx("what's on", notes, now=NOW)
    found = composer_plan.note_events(ctx, datetime.date.fromisoformat(first), datetime.date.fromisoformat(last or first))
    return sorted((e.day.isoformat(), e.text) for e in found)


@pytest.mark.parametrize(("day", "words"), [
    ("2027-01-04", ["Lena is on leave"]), ("2027-01-15", ["Lena is on leave"]), ("2027-01-16", []),
    ("2027-01-11", ["Lena", "Spanish class"]), ("2027-01-18", ["Spanish class"]), ("2027-03-15", ["Spanish class"]),
    ("2027-03-22", []), ("2027-01-22", ["Manchester offsite"]),
    ("2027-01-07", ["Lena"]), ("2027-01-12", ["Dentist moved", "Lena"]), ("2027-01-19", ["Release 3.2"]),
])
def test_a_day_holds_what_its_notes_say_is_on(day, words):
    found = _on(day)
    assert len(found) == len(words) and all(text.startswith(word) for (_, text), word in zip(found, words)), found


def test_a_stretch_already_on_is_said_once_on_the_first_day_asked_about():
    found = [row for row in _on("2027-01-08", "2027-01-14") if "Lena" in row[1]]
    assert found == [("2027-01-08", "Lena is on leave 4-15 January.")]


def test_a_class_is_no_habit_before_it_starts():
    line = "Yoga on Wednesdays at 6pm, starting 20 January."
    assert not composer_day_spans.usual_on(line, NOTES[6], NOW, datetime.date(2027, 1, 13))
    assert composer_day_spans.usual_on(line, NOTES[6], NOW, datetime.date(2027, 2, 3))
    assert composer_day_spans.usual_on("Gym on Mondays at 7am.", "Gym\nGym on Mondays at 7am.", NOW, TODAY)


def test_an_older_note_never_takes_a_day_off_a_newer_one():
    rows = [{"id": 1, "content": NOTES[3], "created_at": NOW - datetime.timedelta(days=9)}, {"id": 2, "content": NOTES[2], "created_at": NOW}]
    found = composer_plan.note_events(Ctx("what's on", rows, now=NOW), datetime.date(2027, 1, 7), datetime.date(2027, 1, 7))
    assert [e.note_id for e in found] == [2]


def test_a_line_that_opens_on_she_names_who():
    assert with_subject("She wants the draft by 8 January.", "Priya (manager)") == "Priya wants the draft by 8 January."


@pytest.mark.parametrize(("question", "lead"), [
    ("how tall is mount everest in feet", "**About 29,032 feet**"), ("how far is the moon in miles", "**About 238,606 miles**"),
    ("how hot is the sun in fahrenheit", "**About 9,932 °F**"),
])
def test_a_fact_is_said_in_the_unit_asked_for(question, lead):
    general = composer_general.answer(question, TODAY)
    assert general and general.text.startswith(lead), general


def test_the_unit_is_asked_for_afterwards():
    whole, _ = composer_follow_general._whole("what's it in kilometres", "how long is a marathon in miles", TODAY, composer_general.answer)  # noqa: SLF001
    assert whole == "how long is a marathon in kilometres"


@pytest.mark.parametrize(("said", "plain"), [
    ("who's doing the payments bug", "who owns the payments bug"), ("who is responsible for the payments bug?", "who owns the payments bug"),
    ("what date is mums party", "when is mum's party"), ("how much do i pay for council tax", "how much is my council tax"),
    ("what day is 4 march", "what day is 4 march"), ("who is doing it", "who is doing it"),
])
def test_another_way_to_ask_whose_when_and_how_much(said, plain):
    assert composer_ask.plainly_kept(said) == plain


def _split(question: str) -> str:
    return composer_general.answer(question, TODAY).text


def test_a_split_says_who_pays_the_odd_pennies():
    said = _split("split 186.50 between 4 people")
    assert "2 pay 46.63 and 2 pay 46.62" in said
    assert "come out" not in _split("split £100 between 4")


def test_a_note_settles_a_misspelling_between_two_words():
    ctx = typo_context.Context({"council": 0.5}, frozenset(), frozenset(), frozenset())
    held = typo_context.CTX.set(ctx)
    try:
        assert question_noise._between(("counsel", "council"), "councel", ("for", "tax", "councel tax"), ())[0] == "council"  # noqa: SLF001
    finally:
        typo_context.CTX.reset(held)


def test_a_debt_with_its_reason_before_the_sum_is_counted():
    from tessellate.ai import composer_worked_sums

    ctx = Ctx("who owes me money", [{"id": 1, "content": "Money\nTom owes me for the tickets £20. Ana owes me £5.", "created_at": NOW}], now=NOW)
    theirs, _, _ = composer_worked_sums._debts_written(ctx)  # noqa: SLF001
    assert sorted(theirs) == [("Ana", "£5", ""), ("Tom", "£20", " for the tickets")]


def test_a_question_about_somebody_the_notes_name_says_so(client):
    client.post("/entries", json={"content": "Maya moved to Leeds in March"})
    with client.stream("POST", "/chat/stream", json={"question": "does Maya like surprises"}) as response:
        said = "".join(json.loads(line).get("delta", "") for line in response.iter_lines() if '"answer"' in line)
    assert "Maya" in said
    assert composer_general.somebody("do I know a Sam") == "Sam" and composer_general.somebody("does it rain") == ""


def test_a_note_known_by_its_day_is_no_name_to_open_by():
    """"Open the your note of 2 December note" was the chip under an answer about the rent."""
    from tessellate.ai import composer_talk

    by_day = "**$1,950**: “Rent goes up”, from [your note of 2 December](#/notes/21)."
    assert composer_talk.previous("what is my rent", by_day, datetime.date(2026, 12, 27)).note == ""
    assert composer_talk.previous("what is my rent", "$1,950, in [Flat](#/notes/21).", datetime.date(2026, 12, 27)).note == "Flat"


def test_a_model_is_given_the_background_the_ask_was_told_with(client, session, monkeypatch):
    """"My script throws IndexError, what does that mean" reached the model as "what does that mean"."""
    from tessellate.api import chat_service, chat_turn
    from tessellate.api.chat_request import ChatRequest

    asked = "my python script throws IndexError: list index out of range, what does that mean"
    for by_model, whole in ((True, True), (False, False)):
        monkeypatch.setattr(chat_turn, "model_may_run", lambda by_model=by_model: by_model)
        body = ChatRequest(question=asked)
        chat_service._begun(body, session)
        assert (body.question == asked) is whole, body.question
