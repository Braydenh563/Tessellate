"""The Statistics page's ask box against counted truth (owner, 2026-12-22: "improve and expand on the statistics page and
the composer in it"). `_stats_questions.ASKED` is the table; each row is asked in full words, and a follow-on is asked
with what came before it."""

from __future__ import annotations

import pytest

from tessellate.ai import stats_ask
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
