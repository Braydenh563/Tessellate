"""L-chat-337 / L-chat-338 remainder (composer audit 2026-12-06, #21 #22)."""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask


def _unlinked(said):
    """Each note is named with its link since the one table reader says this (L-chat-3660); the words are as they were."""
    return re.sub(r"\[(\*\*[^\]]+)\]\([^)]*\)", r"\1", said)


def _said(client, q: str) -> str:
    return _ask(client, q, use_tools=False, notes_only=True, answer_from="notes")["text"]


def _seed(session, *rows):
    for content, when in rows:
        e = manager.create_entry(session, content)
        e.created_at = e.updated_at = datetime.fromisoformat(when)
    session.commit()


GYM = [("# Gym routine\n\nMon squat, Wed bench, Fri deadlift. Oats and banana before morning gym.", "2026-11-02T09:00"),
       ("# Gym progress\n\nBench 55 kg to 67.5 kg. Squat 70 kg to 85 kg.", "2026-11-05T09:00"),
       ("# Meal prep\n\nSunday: cook rice, chicken, roasted veg for five days.\n\nA longer note about prep containers and sauces and snacks for the week ahead.", "2026-11-20T09:00")]


def test_two_named_notes_are_compared_not_counted(client, session):
    _seed(session, *GYM)
    said = _said(client, "compare my gym routine and gym progress")
    assert "mention" not in said.split("\n")[0] and "**Gym routine**" in said and "**Gym progress**" in said, said
    assert not said.startswith("."), said


def test_longer_between_two_notes_reads_the_two_notes_even_when_asked_with_note(client, session):
    _seed(session, *GYM)
    for q in ("which is longer, my gym routine or my meal prep note", "which is longer, gym routine or meal prep"):
        said = _said(client, q)
        assert _unlinked(said).startswith("**Meal prep** is the longer note: 23 words against 12 in **Gym routine**"), said


def test_the_offered_busiest_month_ask_answers(client, session):
    _seed(session, *GYM, ("# Old plan\n\nSomething from September.", "2026-09-02T09:00"))
    said = _said(client, "which was my busiest month")
    #: "You wrote the most notes in November 2026: 3", the Statistics page's own sentence since 2026-12-22.
    assert "most notes in November 2026: 3" in said, said


def test_a_period_summary_answers_with_the_period_notes_not_nothing(client, session):
    _seed(session, *GYM, ("# Old plan\n\nSomething from September.", "2026-09-02T09:00"))
    for q in ("sum up my november", "summarise november", "sum up my notes from november"):
        said = _said(client, q)
        #: The month is the activity recap now (by theme past MIN_NOTES, L-chat-337 r9): its head, all three notes, not September's.
        assert "In November you made three notes" in said and "Old plan" not in said, said
        assert all(t in said for t in ("Gym routine", "Gym progress", "Meal prep")), said
