"""The days a note names, and whether a sentence tells of the past (split out of `composer_body` to keep it under its line cap).

Pure lookups over the fact graph; `composer_body`, `composer_slots`, `composer_doings`, `composer_lists` and the digest read them here. Imports run one way, never back to the layers that read them."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_versus, recognise as rec, recognise_questions
from tessellate.ai.composer_read import NoteView


def _days_named(view: NoteView, today: date, tense: str) -> list[tuple[date, int]]:
    """The days a note names on the side of today `tense` asks ("future" or
    "past"), each with where it is written."""
    from tessellate.ai import factgraph

    ahead = tense == "future"
    dated = []
    #: The route's notes carry their day as `written` words and no ISO
    #: `created_at`, which the fact graph anchors "Friday" and a bare day and
    #: month on: handed over, as `_insights_for` does (measured 2026-10-18:
    #: "what is due this week" found no day in notes that name three).
    note = {**view.note, "created_at": view.written.isoformat()} if view.written and not view.note.get("created_at") else view.note
    content = str(note.get("content") or "")
    for fact in factgraph.facts(note):
        if fact.kind != "date" or not fact.when or fact.when[2] != "day":
            continue
        day = composer_versus.fact_day(fact, today, tense, content) if ahead else fact.when[0]
        if ahead and told_as_past(content, fact.start):
            continue
        if _a_schedule_day(content, fact):
            continue
        if day >= today if ahead else day <= today:
            dated.append((day, fact.start))
    return dated


def _a_schedule_day(content: str, fact) -> bool:  # noqa: ANN001
    """A weekday of a recurring schedule, said alone, is a habit and not a day that falls due (item 8)."""
    if fact.text.strip().lower() not in _WEEKDAY_WORDS:
        return False
    start = max(content.rfind(m, 0, fact.start) for m in (". ", "! ", "? ", "\n")) + 1
    stops = [i for i in (content.find(m, fact.start) for m in (". ", "! ", "? ", "\n")) if i >= 0]
    return rec.recurring_schedule(content[start: min(stops) if stops else len(content)])


_WEEKDAY_WORDS = frozenset("monday tuesday wednesday thursday friday saturday sunday".split())


def told_as_past(content: str, at: int) -> bool:
    """Whether the sentence of `content` holding `at` tells of something that
    happened (`recognise.told_as_past`, audit 1030 Z26)."""
    start = max(content.rfind(m, 0, at) for m in (". ", "! ", "? ", "\n")) + 1
    stops = [i for i in (content.find(m, at) for m in (". ", "! ", "? ", "\n")) if i >= 0]
    return recognise_questions.told_as_past(content[start: min(stops) if stops else len(content)])
