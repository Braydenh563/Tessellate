"""The days a note names, and whether a sentence tells of the past (split out of `composer_body` to keep it under its line cap).

Pure lookups over the fact graph; `composer_body`, `composer_slots`, `composer_doings`, `composer_lists` and the digest read them here. Imports run one way, never back to the layers that read them."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_versus, recognise_questions, when
from tessellate.ai import recognise as rec
from tessellate.ai.composer_ask import _holds
from tessellate.ai.composer_read import NoteView
from tessellate.core.calendar_words import WEEKDAYS_LOWER


def _days_named(view: NoteView, today: date, tense: str) -> list[tuple[date, int]]:
    """The days a note names on the side of today `tense` asks ("future" or
    "past"), each with where it is written."""
    if getattr(view, "kind", "note") == "reminder" and view.written:
        return _due_day(view.written, today, tense == "future")
    return _note_days(view, today, tense)


def _note_days(view: NoteView, today: date, tense: str) -> list[tuple[date, int]]:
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
        if _open_start(fact, ahead) or (ahead and told_as_past(content, fact.start)) or _a_schedule_day(content, fact):
            continue
        day = _day_ahead(fact, view.written, today, content) if ahead else fact.when[0]
        if day >= today if ahead else day <= today:
            dated.append((day, fact.start))
    return dated


def _due_day(due: date, today: date, ahead: bool) -> list[tuple[date, int]]:
    """A reminder's day is when it falls due (audit 1222 b1: "when do I fly" named the reminder and said it had no date)."""
    return [(due, 0)] if due == today or (due > today) == ahead else []


def _day_ahead(fact, written: date | None, today: date, content: str) -> date:  # noqa: ANN001
    return _weekday_ahead(fact, written) or composer_versus.fact_day(fact, today, "future", content)


def _weekday_ahead(fact, written: date | None) -> date | None:  # noqa: ANN001
    """"Report due Friday" is the Friday after the note was written: the fact graph reads a bare weekday back a
    week, so what was due on Friday was denied (audit 1222 c1). A line told as past never gets here."""
    said = re.sub(r"^(?:on|by|this|until|till|before)\s+", "", fact.text.strip().lower())
    found = when.span(said, written, "future") if written and said in _WEEKDAY_WORDS else None
    return found[0] if found else None


def _open_start(fact, ahead: bool) -> bool:  # noqa: ANN001
    """"before March" is an open range from 1970-01-01; its start is no day the note names (audit 1221 C-05)."""
    return not ahead and fact.when[0].year <= 1970


def _a_schedule_day(content: str, fact) -> bool:  # noqa: ANN001
    """A weekday of a recurring schedule, said alone, is a habit and not a day that falls due (item 8)."""
    if fact.text.strip().lower() not in _WEEKDAY_WORDS:
        return False
    start = max(content.rfind(m, 0, fact.start) for m in (". ", "! ", "? ", "\n")) + 1
    stops = [i for i in (content.find(m, fact.start) for m in (". ", "! ", "? ", "\n")) if i >= 0]
    return rec.recurring_schedule(content[start: min(stops) if stops else len(content)])


_WEEKDAY_WORDS = frozenset(WEEKDAYS_LOWER)


def on_day(said: str) -> str:
    """A window as a sentence says it: "on Friday" for a bare weekday, any other as it is."""
    return f"on {said.capitalize()}" if said.lower() in _WEEKDAY_WORDS else said


def told_as_past(content: str, at: int) -> bool:
    """Whether the sentence of `content` holding `at` tells of something that
    happened (`recognise.told_as_past`, audit 1030 Z26)."""
    start = max(content.rfind(m, 0, at) for m in (". ", "! ", "? ", "\n")) + 1
    stops = [i for i in (content.find(m, at) for m in (". ", "! ", "? ", "\n")) if i >= 0]
    return recognise_questions.told_as_past(content[start: min(stops) if stops else len(content)])


def gone_by(view: NoteView, sentence, today: date) -> int:  # noqa: ANN001
    """How many days ago the one day `sentence` names was, when every day it names is behind `today`; 0 otherwise.
    A "when is it" whose answer has passed says so (L-chat-941: "when is my mid sem" gave 14 Dec on 20 Dec)."""
    #: A bare weekday ("Visit on Friday") is pinned to a date by `composer_digest_sentences._pin_weekdays`, which reads it
    #: from the note's own week; the fact graph reads "on Friday" back a week, so the two disagree: no "ago" is said.
    if _WEEKDAY_WORDS & set(re.findall(r"[a-z]+", sentence.text.lower())):
        return 0
    inside = lambda found: [d for d, at in found if sentence.start <= at < sentence.end]  # noqa: E731
    past = inside(_days_named(view, today, "past"))
    return (today - max(past)).days if past and not inside(_days_named(view, today, "future")) and max(past) < today else 0


def ago_note(out, lead, shape: str, broad: bool) -> None:  # noqa: ANN001
    """Say "That was N days ago." after a when-answer whose day has passed (L-chat-941)."""
    if shape == "when" and not broad and out.today and (ago := gone_by(out.views[lead.note_id], lead, out.today)):
        out.m(f" That was {ago} day{'s' if ago != 1 else ''} ago.")


def said_as_event(question: str, best, stems, holds) -> bool:  # noqa: ANN001
    """True when "when did I start X" has its answer in a sentence of `best` ("Started playing X in March"), not in the note's day."""
    if not re.search(r"\b(?:start|begin)\b", question, re.I):
        return False
    return any(re.search(r"\b(?:start(?:ed)?|began|begun)\b", s.text, re.I) and any(holds(t, {w.lower() for w in re.findall(r"\w+", s.text)}) for t in stems) for s in best.sentences)


def _best_dated_title(stems: set, views_list: list):  # noqa: ANN202
    """The dated note whose name holds every stem, the better-ranked on a tie;
    None when no note's name holds them all."""
    best, hits = None, 0
    for view in views_list:
        if view.written is None or not view.titled:
            continue
        held = sum(1 for t in stems if _holds(t, view.title_words | view.filed_words))
        if held > hits or (held == hits and held and best is not None and view.rank < best.rank):
            best, hits = view, held
    return best if best is not None and hits >= len(stems) else None
