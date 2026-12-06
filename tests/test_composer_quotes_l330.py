"""L-chat-330 and L-chat-331: a quoted span is the note's own words; a salutation,
a repeated stop and a stale "yesterday" never reach the answer."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import composer

TODAY = dt.date(2026, 12, 6)


def _note(i: int, content: str, month: int, day: int) -> dict:
    at = dt.datetime(2026, month, day, 10)
    return {"id": i, "content": content, "created_at": at, "updated_at": at, "category": "Personal"}


def _quoted(question: str, notes: list[dict]) -> list[tuple]:
    result = composer.compose(question, notes, today=TODAY)
    return [p for p in result["parts"] if p[0] == "quote"], result


def test_l330_code_is_quoted_as_written_and_is_a_span_of_the_note():
    notes = [_note(1, "# budget.py\n\nrent = 280\nfood = 90\nprint(rent + food)", 11, 8)]
    quotes, result = _quoted("what is in budget.py", notes)
    assert quotes
    for part in quotes:
        assert part[1].rstrip(".") in notes[0]["content"], part
    assert "Print(" not in result["text"] and "Rent = 280" not in result["text"]


def test_l331_salutation_and_double_stops_are_dropped_and_what_is_left_is_a_span():
    notes = [_note(1, "# Diary\n\nDear diary, tom and I got the dungeon project to compile!! Ten to go.", 11, 22)]
    result = composer.compose("what did I write about the dungeon project", notes, today=TODAY)
    assert "Dear diary" not in result["text"] and "!!" not in result["text"]


def test_l331_one_shifter_says_we_our_and_us_as_you():
    from tessellate.ai import realise, supersede
    from tessellate.ai.composer_slots import _yours

    assert realise.shift_person("We agreed to push the launch, our designer is out.") == "You agreed to push the launch, your designer is out."
    assert realise.shift_person("we're late, call us") == "you're late, call you"
    assert realise.shift_person("Let us know if the venue changes.") == "Let us know if the venue changes."
    assert realise.shift_person("ran into a uni friend and we caught the next one") == "ran into a uni friend and the two of you caught the next one"
    #: The other places that said a note back in the second person use the same one.
    assert supersede._you("our flat in Leeds") == _yours("our flat in Leeds") == "your flat in Leeds"


def test_l331_a_comma_splice_said_back_is_joined():
    from tessellate.ai import realise

    assert realise.mend_splice("you called mum, she was fine.") == "you called mum, and she was fine."
    for kept in ("fed the dog, took the bins out", "In Rome, it was hot", "After you called, she was fine"):
        assert realise.mend_splice(kept) == kept


def test_l331_a_stale_yesterday_said_back_is_the_day_and_a_quote_keeps_its_words():
    notes = [_note(1, "# Mum\n\nYesterday I called mum, she was fine. We talked for an hour.", 11, 3)]
    result = composer.compose("when did I call mum", notes, today=TODAY)
    assert "On 2 November you called mum, and she was fine." in result["text"], result["text"]
    assert "Yesterday" not in result["text"]


def test_l331_the_last_week_of_term_is_not_a_day_and_a_gone_tomorrow_was_a_plan():
    from tessellate.ai import composer_digest

    notes = [_note(1, "# Term\n\nThe last week of term is busy, I have three essays due. Tomorrow I start the first one.", 10, 20)]
    said = composer_digest.answer("what about the last week of term", notes, today=TODAY)["text"]
    assert said.startswith("The last week of term"), said
    assert "you were going to start the first one" in said, said
