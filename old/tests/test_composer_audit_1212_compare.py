"""Composer audit 2026-12-12 row 18 (L-chat-487), in part: "compare my two
5km runs" ended "“Ran 5km in 27:40 along the…” is the longer, 10 words to
8.": word count is no verdict; the times both runs give are. Fixed clock."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat


def _runs(session, *lines):
    for line in lines:
        manager.create_entry(session, line, "Health", tags=["running"])
    session.commit()


def test_two_runs_are_compared_on_their_times(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _runs(session, "Ran 5km in 27:40 along the river.", "Ran 5km in 29:10. Knee hurt a bit.")
    said = _chat(client, "compare my two 5km runs")["text"]
    assert "words to" not in said, said
    assert "is the quicker, 27:40 to 29:10" in said, said


def test_two_notes_with_no_shared_measure_get_no_verdict(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _runs(session, "Ran 5km along the river with Sam, lovely morning.", "Ran 5km in the rain.")
    said = _chat(client, "compare my two 5km runs")["text"]
    assert "words to" not in said and "the longer" not in said, said


#: The rest of the row on the shared 1212 notebook: a name of two words is
#: matched as a phrase, two notes named by month are compared on the amounts
#: they share, and an amount now against the one a later month gives is said
#: with its difference. Word count is no verdict anywhere.
def test_a_two_word_name_is_counted_as_a_phrase(client, session, monkeypatch):
    from tests._seed_composer_1212 import NOW as NOW_1212, seed

    pin_clock(monkeypatch, NOW_1212)
    seed(session)
    said = _chat(client, "atomic habits vs deep work")["text"]
    #: Read aloud: "Two notes mention Atomic Habits and two mention Deep Work."
    assert said.startswith("Two notes mention Atomic Habits and two mention Deep Work."), said


def test_two_month_notes_are_compared_on_their_amounts(client, session, monkeypatch):
    from tests._seed_composer_1212 import NOW as NOW_1212, seed

    pin_clock(monkeypatch, NOW_1212)
    seed(session)
    said = _chat(client, "compare November and October")["text"]
    #: Read aloud: "Budget November against Budget October: rent 1800 in both, groceries 380 against 420 and eating out 90 against 160."
    assert "Budget November** against **Budget October**: rent 1800 in both, groceries 380 against 420 and eating out 90 against 160." in said, said
    assert "words" not in said, said


def test_an_amount_now_against_a_later_month(client, session, monkeypatch):
    from tests._seed_composer_1212 import NOW as NOW_1212, seed

    pin_clock(monkeypatch, NOW_1212)
    seed(session)
    said = _chat(client, "compare rent now and rent in January")["text"]
    #: Read aloud: "Rent is $1,800 now and $1,950 from January, $150 more."
    assert said.startswith("Rent is $1,800 now and $1,950 from January, $150 more."), said
