"""Days a note gives as a stretch, a course or a move, for "what's on in the second week of January" (L-chat-8402).

"Lena is on leave 4-15 January" is on every day of it; "Spanish class Mondays 7pm, starts 11 January. 10 weeks" is
on ten Mondays and none before; "moved from 12 Jan to 19 Jan" is on the 19th, and what a newer note says is "not 7
January" is off the 7th.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from tessellate.ai import recognise, study
from tessellate.ai.recognise_windows import _WEEKDAY_CODES
from tessellate.core.lazyre import lazy_compile

_MOVED = lazy_compile(r"\b(?:moved|pushed|postponed|changed|shifted|rescheduled|brought forward|put back|delayed)\b", re.I)
_STARTS = lazy_compile(r"[\s,;(]*\b(?:start(?:s|ing)?|begin(?:s|ning)?|from)(?: on)?\W*$", re.I)
_MEETS = lazy_compile(r"\b(\d{1,2}) (?:weeks?|sessions|classes|lessons|evenings|mornings)\b", re.I)
_NOT_THAT = lazy_compile(r"\b(?:not|no longer|instead of|rather than|from)(?: on)?(?: the)?\W*$", re.I)
_DAY_ONLY = lazy_compile(r"\bBYDAY=(MO|TU|WE|TH|FR|SA|SU)\b(?!,)")
#: Longer than this is a term or a lease, not something that is on.
_LONGEST = timedelta(days=62)

Stretch = tuple[date, date, str]


def _read(sentence: str, anchor: datetime) -> list:
    return [x for x in recognise.recognise(sentence, now=anchor, tense="future") if not x.rank]


def moves(sentence: str) -> bool:
    """Whether it says something changed day: told as past, and still ahead."""
    return bool(_MOVED.search(sentence))


def _day(value: object) -> date | None:
    return value.date() if isinstance(value, datetime) else value if isinstance(value, date) else None


def stretches(sentence: str, content: str, anchor: datetime) -> list[Stretch]:
    """The (first day, last day, words) a sentence gives, or nothing when it names a day in the plain way."""
    found = _read(sentence, anchor)
    if moved := _moved_to(sentence, found):
        return [(moved, moved, sentence)]
    if course := _course(sentence, content, found):
        return course
    run = next((x for x in found if x.kind == "range" and isinstance(x.value, tuple) and _day(x.value[0]) and _day(x.value[1])), None)
    if run is None:
        return []
    first, last = _day(run.value[0]), _day(run.value[1])
    return [(first, last, sentence)] if timedelta(0) <= last - first <= _LONGEST else []


def _moved_to(sentence: str, found: list) -> date | None:
    """"Moved from 12 Jan to 19 Jan": the 19th."""
    if not _MOVED.search(sentence):
        return None
    run = next((x for x in found if x.kind == "range" and isinstance(x.value, tuple)), None)
    if run is not None:
        return _day(run.value[1])
    days = [x for x in found if x.kind in ("date", "datetime")]
    kept = [x for x in days if not _NOT_THAT.search(sentence[:x.start])]
    return _day(kept[0].value) if kept and len(kept) < len(days) else None


def _course(sentence: str, content: str, found: list) -> list[Stretch]:
    weekly = next((m for x in found if x.kind == "recurrence" and (m := _DAY_ONLY.search(str(x.value)))), None)
    start = _start(sentence, found) if weekly else None
    if start is None:
        return []
    first = _day(start.value)
    first += timedelta(days=(_WEEKDAY_CODES.index(weekly[1]) - first.weekday()) % 7)
    meets = _MEETS.search(next((row for row in content.splitlines() if sentence in row), sentence))
    later = _STARTS.sub("", sentence[:start.start]) + sentence[start.end:]
    days = [first + timedelta(weeks=n) for n in range(int(meets[1]) if meets else 1)]
    return [(day, day, later if n else sentence) for n, day in enumerate(days)]


def _start(sentence: str, found: list):  # noqa: ANN202
    """The date a line says it starts on, or None."""
    return next((x for x in found if x.kind in ("date", "datetime") and _day(x.value) and _STARTS.search(sentence[:x.start])), None)


def usual_on(sentence: str, content: str, anchor: datetime, day: date) -> bool:
    """Whether a weekly line with a first day is still only a habit on `day`: after its start, and with no count of
    weeks (one that says how many is listed on each)."""
    course = _course(sentence, content, _read(sentence, anchor)) if re.search(r"\d", sentence) else []
    return not course or len(course) == 1 and day > course[0][0]


def dropped(sentence: str, anchor: datetime) -> list[date]:
    """The days a sentence says a thing is no longer on: "it is now 12 January, not 7 January"."""
    found = _read(sentence, anchor)
    if _MOVED.search(sentence) and (run := next((x for x in found if x.kind == "range" and isinstance(x.value, tuple)), None)):
        return [_day(run.value[0])] if _day(run.value[0]) else []
    days = [x for x in found if x.kind in ("date", "datetime")]
    off = [x for x in days if _NOT_THAT.search(sentence[:x.start])]
    return [d for x in off if (d := _day(x.value))] if len(off) < len(days) else []


_MAY_DROP = lazy_compile(r"\b(?:not|no longer|instead of|rather than|from)\b", re.I)


def without_dropped(events: list, notes: list[dict], sentences, anchor) -> list:  # noqa: ANN001
    """`events` less those a note at least as new says are on another day. `sentences` gives a note's dated
    sentences and `anchor` the day it is read against."""
    if len(events) < 2:
        return events
    made = {n.get("id"): anchor(n) for n in notes}
    gone = [
        (day, set(study.content_stems(study.title_of(str(n.get("content") or "")))), n.get("id"))
        for n in notes if _MAY_DROP.search(str(n.get("content") or ""))
        for s in sentences(str(n.get("content") or "")) if _MAY_DROP.search(s)
        for day in dropped(s, made[n.get("id")])
    ]
    return [e for e in events if not any(_off(e, row, made) for row in gone)]


def _off(event, row: tuple, made: dict) -> bool:  # noqa: ANN001
    day, about, by = row
    return (event.day == day and event.note_id != by and event.note_id in made and made[by] >= made[event.note_id]
            and bool(about & set(study.content_stems(f"{event.title} {event.text}"))))
