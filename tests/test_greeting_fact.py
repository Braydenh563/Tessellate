"""The one true fact a greeting names (L-chat-954, L-chat-1106): its order, and that nothing true is no fact."""

from datetime import datetime
from types import SimpleNamespace

from tessellate.ai import greeting_fact as gf
from tessellate.ai import greeting_reply as gr

#: A fixed clock: Sunday 20 December 2026, 10:30.
NOW = datetime(2026, 12, 20, 10, 30)


def _row(text, due, done=False):
    return {"text": text, "due_at": due, "done": done}


def test_overdue_comes_before_due_today():
    rows = [_row("Pay rent", datetime(2026, 12, 20, 18, 0)), _row("Call the bank", datetime(2026, 12, 19, 9, 0))]
    fact = gf._reminder_fact(rows, NOW)
    assert (fact.kind, fact.text) == ("overdue", "\u201cCall the bank\u201d was due yesterday.")


def test_the_most_recently_overdue_is_the_one_named():
    rows = [_row("Old", datetime(2026, 12, 1, 9, 0)), _row("Newer", datetime(2026, 12, 17, 9, 0))]
    assert gf._reminder_fact(rows, NOW).text == "\u201cNewer\u201d was due on Thursday."


def test_due_today_names_the_next_one_and_its_time():
    rows = [_row("Pay rent", datetime(2026, 12, 20, 18, 0)), _row("Stand up", datetime(2026, 12, 20, 9, 0))]
    fact = gf._reminder_fact(rows, NOW)
    assert (fact.kind, fact.text) == ("due_today", "\u201cPay rent\u201d is due at 6pm.")


def test_a_done_reminder_and_a_future_one_are_no_fact():
    rows = [_row("Done", datetime(2026, 12, 19, 9, 0), done=True), _row("Later", datetime(2026, 12, 28, 9, 0))]
    assert gf._reminder_fact(rows, NOW) is None


def test_a_milestone_is_said_only_when_reached_exactly():
    assert gf._milestone_fact(SimpleNamespace(streak=30, total=12)).text == "Today is day 30 of your capture streak."
    assert gf._milestone_fact(SimpleNamespace(streak=3, total=500)).text == "Your notebook now holds 500 notes."
    assert gf._milestone_fact(SimpleNamespace(streak=3, total=12)) is None


def test_the_reply_check_wants_the_fact_named_no_question_and_few_words():
    fact = "\u201cCall the bank\u201d was due yesterday."
    assert gr.acceptable("Good morning, and the bank call was due yesterday", ".", fact)
    assert not gr.acceptable("Good morning", ".", fact)
    assert not gr.acceptable("Was the bank call due yesterday", "?", fact)
    assert not gr.acceptable("Good morning and the bank call was due yesterday so please do ring them", ".", fact)
    assert gr.acceptable("Good morning", ".")
