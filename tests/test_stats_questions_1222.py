"""The Statistics page's ask box against counted truth (owner, 2026-12-22: "improve and expand on the statistics page and
the composer in it"). `_stats_questions.ASKED` is the table; each row is asked in full words, and a follow-on is asked
with what came before it."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import stats_ask, stats_book, stats_period, stats_read
from tessellate.ai.stats_book import THINGS
from tessellate.ai.stats_phrase import question
from tests import _stats_notebook as nb
from tests._clock import pin_clock
from tests._stats_questions import ASKED, is_right


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    return session


def _said(session, question: str, before: tuple[str, ...]):  # noqa: ANN001, ANN202
    asked = ""
    for one in before:
        asked = stats_ask.ask(one, session, nb.NOW, {}, 0, asked).asked
    return stats_ask.ask(question, session, nb.NOW, {}, 0, asked)


def test_the_table_is_wide_enough():
    assert len(ASKED) >= 80 and len({q for q, *_ in ASKED}) == len(ASKED)


@pytest.mark.parametrize(("question", "before", "want"), ASKED, ids=[q for q, *_ in ASKED])
def test_every_question_is_answered_with_the_count(book, question, before, want):
    done = _said(book, question, before)
    assert is_right(done.kind, done.text, want), f"{question!r} {want} said {done.kind}: {done.text}"


_MONTH = stats_period.named("month", nb.TODAY)
_BEFORE = stats_period.unit_before(_MONTH)
_SHAPES = {"count": {}, "group": {"by": "month"}, "end": {"by": "weekday"}, "average": {"per": "week"}, "compare": {}, "share": {}}
#: What falls due is asked of the days to come, and space is asked by its size.
_KEYS = sorted(set(THINGS) - {"days", "reminders_due", "reminders_waiting", "storage"})


@pytest.mark.parametrize("key", _KEYS)
def test_a_next_question_reads_back_as_the_question_it_is(book, key):
    """What the box offers next is typed for the person: read again, it has to ask the very same thing."""
    shelf = stats_book.book(book, nb.NOW)
    for op, more in _SHAPES.items():
        for periods in ((_MONTH, _BEFORE),) if op == "compare" else ((), (_MONTH,)):
            ask = stats_read.Ask(things=(key,), op=op, periods=periods, **more)
            said = question(ask, nb.TODAY)
            assert stats_read.read(said, shelf, nb.NOW) == ask, said


def test_a_next_question_is_of_things_not_of_what_was_done():
    """"Overdue reminders do I have by month?" was offered (blind test, 2026-12-22)."""
    for key in _KEYS:
        for op in ("group", "end", "average"):
            said = question(stats_read.Ask(things=(key,), op=op, **_SHAPES[op]), nb.TODAY)
            assert not re.search(r"\b(?:do|did|have) i\b", said, re.I), said
