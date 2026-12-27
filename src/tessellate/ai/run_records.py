"""Runs as records (L-chat-629): every run the notes hold, read once into a
row of date, distance, time, pace, place and note, so a question in any
wording can be answered as a query over them (L-chat-627's reader).

A run is a line or sentence that gives a distance (a length the recogniser
reads, 100 m to 250 km) in a note about running: the sentence says ran, run,
jog or a race, or the note is tagged or titled as one. "Drove 120km to Bath",
"walked 5km" and "Run a half marathon" (a goal, no distance read) are no
runs. Dates, distances and times are read by the recogniser only
(`tests/test_one_reader.py`); this file reads words, never a value.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time

from tessellate.ai import recognise
from tessellate.ai.recognise_units import stopwatch_times
from tessellate.core import clock, first_line
from tessellate.core.sentence_end import SENTENCE_END

#: A sentence about a run: "Ran 5km", "a 10k run", "jogged", "parkrun", "race".
_RUN_WORD = re.compile(r"\b(?:ran|run|runs|running|jog|jogs|jogged|jogging|parkrun|race|raced|tempo|intervals|long run)\b", re.I)
#: Any other way of covering ground: that sentence is no run unless it also says one.
_OTHER_WAY = re.compile(r"\b(?:drove|drive|driving|walked|walk|walking|hiked|hike|cycled|cycle|cycling|rode|ride|biked|swam|swim|flew|commute)\b", re.I)
#: A run that is wanted, not done: "Run a half marathon" in a goals list, "plan to run 10k".
_WANTED = re.compile(r"\b(?:goal|goals|plan to|want to|hope to|aim to|going to|will|should|training plan)\b", re.I)
#: A run that was done: a past verb, else the line must give a time or a dated day ("Tuesday 5 km easy" is a plan).
_DONE = re.compile(r"\b(?:ran|jogged|raced|did|done|finished|completed|parkrun|managed|felt|went|got)\b", re.I)
_RUN_TAGS = frozenset({"running", "run", "runs", "jogging", "parkrun", "strava"})
#: "along the river", "around the park", "at Victoria Park", "in Hyde Park".
_PLACE = re.compile(r"\b(?:along|around|round|through|at|in|by|on)\s+(?P<p>(?:the\s+)?[A-Za-z][A-Za-z' -]{1,40}?)(?=\s*(?:[,.;!?]|$|\s(?:with|and then|before|after|then)\b))", re.I)
_PLACE_NOT = re.compile(r"^(?:the\s+)?(?:rain|sun|heat|cold|wind|morning|evening|afternoon|night|dark|snow|total|all|a\s+row|my\s+\w+|\w+\s+(?:pace|minutes?|mins?|hours?))$", re.I)
_SPLIT = re.compile(r"\n+|" + SENTENCE_END + r"\s+(?=[A-Z])")


@dataclass(frozen=True)
class Run:
    """One run, as the note says it. `metres` and `seconds` are what the
    recogniser read; `distance` and `time` are as written."""

    entry_id: int
    day: date
    metres: float
    distance: str
    seconds: int | None
    time: str | None
    place: str
    note: str

    @property
    def pace(self) -> float | None:
        """Seconds per kilometre, or None when no time was given."""
        return self.seconds / (self.metres / 1000) if self.seconds else None

    @property
    def month(self) -> str:
        return self.day.strftime("%Y-%m")


def pace_words(seconds_per_km: float | None) -> str:
    """"5:32 a km" (`composer_tally`'s words), or "" when there is no time."""
    if not seconds_per_km:
        return ""
    whole = round(seconds_per_km)
    return f"{whole // 60}:{whole % 60:02d} a km"


def time_words(seconds: int | None) -> str:
    """"27:40" or "1:05:30", the way a stopwatch shows it."""
    if seconds is None:
        return ""
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


def _tags(entry) -> set[str]:  # noqa: ANN001
    raw = getattr(entry, "tags", None) or "[]"
    try:
        found = json.loads(raw) if isinstance(raw, str) else list(raw)
    except ValueError:
        return set()
    return {str(t).lower() for t in found}


def _running_note(entry) -> bool:  # noqa: ANN001
    title = first_line.of(entry.content)
    return bool(_tags(entry) & _RUN_TAGS) or bool(re.search(r"\b(?:run|runs|running|jog|jogging|parkrun)\b", title, re.I))


#: "A gel every 40 minutes, salt at 25 km": a point on the way or a rhythm, not how far or how long the run was (audit 1222).
_NOT_WHOLE = re.compile(r"\b(?:every|each|per|at|from)\s+(?:about\s+|around\s+)?$", re.I)
#: Nobody runs a kilometre faster than this over a distance: "21 km in 2:04" is two hours and four minutes.
_FASTEST_KM = 120
_SPRINT = 1500


def _distance(piece: str) -> recognise.Measure | None:
    lengths = [m for m in recognise.measures(piece) if m[0] == "length" and 100 <= m[1] <= 250_000 and not _NOT_WHOLE.search(piece[:m.at])]
    return lengths[0] if lengths else None


def _duration(piece: str, measure: recognise.Measure) -> tuple[int, str] | None:
    """The run's time: a stopwatch time, else a duration ("31 minutes"), after the distance where there is one."""
    after, metres = measure.end, measure[1]
    watch = stopwatch_times(piece)
    if watch:
        seconds, start, end = min(watch, key=lambda w: (w[1] < after, w[1]))
        said = piece[start:end]
        if metres >= _SPRINT and said.count(":") == 1 and seconds / (metres / 1000) < _FASTEST_KM:
            seconds *= 60
        return seconds, said
    spans = [m for m in recognise.measures(piece) if m[0] == "time" and m[1] >= 60 and not _NOT_WHOLE.search(piece[:m.at])]
    if not spans:
        return None
    first = spans[0]
    return round(first[1]), piece[first.at:first.end]


def _day(piece: str, made: date) -> date:
    """The day a line names: "15 Nov: 5km", "on Tuesday" or "yesterday" from the day it was written, else that day."""
    for year, month, number, _weekday in recognise.date_mentions(piece):
        if month is None:
            continue
        try:
            day = date(year or made.year, month, number)
        except ValueError:
            continue
        #: A log kept in one note goes on after the day it was begun: "17 October" in a note of 3 October is this October's.
        if year is None and day > made and day > clock.wall().date():
            day = date(made.year - 1, month, number)
        return day
    spans = recognise.recognise(piece, now=datetime.combine(made, time(12)))
    named = [s.value for s in spans if s.kind == "date" and s.rank == 0 and type(s.value) is date and s.value <= made]
    return named[0] if named else made


def _place(piece: str, cut: list[tuple[int, int]]) -> str:
    text = piece
    for start, end in sorted(cut, reverse=True):
        text = text[:start] + " " * (end - start) + text[end:]
    for found in _PLACE.finditer(text):
        place = re.sub(r"\s+", " ", found.group("p")).strip()
        if place and not _PLACE_NOT.match(place):
            return place
    return ""


def _is_run(piece: str, note_is_running: bool) -> bool:
    says_run = bool(_RUN_WORD.search(piece))
    if _OTHER_WAY.search(piece) and not says_run:
        return False
    if _WANTED.search(piece):
        return False
    return says_run or note_is_running


def _run_in(body: str, made: date, entry_id: int, running: bool) -> Run | None:
    """The run one line or sentence records, if it records one."""
    measure = _distance(body)
    if measure is None or not _is_run(body, running):
        return None
    took = _duration(body, measure)
    if not (took or _DONE.search(body) or any(month for _y, month, _d, _w in recognise.date_mentions(body))):
        return None
    cut = [(measure.at, measure.end)]
    if took:
        start = body.find(took[1])
        cut.append((max(0, start - 3), start + len(took[1])))
    return Run(entry_id=entry_id, day=_day(body, made), metres=measure[1], distance=body[measure.at:measure.end].strip(),
               seconds=took[0] if took else None, time=took[1] if took else None, place=_place(body, cut), note="")


def runs_of(entry) -> list[Run]:  # noqa: ANN001
    """Every run `entry` records, in the order written. A note of one run
    keeps its other sentences as that run's note ("Knee hurt a bit.")."""
    content = entry.content or ""
    made = (entry.created_at or clock.wall()).date()
    running = _running_note(entry) or bool(_RUN_WORD.search(content))
    pieces = [p.strip() for p in _SPLIT.split(content) if p.strip()]
    found = [(at, run) for at, piece in enumerate(pieces) if (run := _run_in(piece.lstrip("#").strip(), made, entry.id, running))]
    if len(found) != 1:
        return [run for _at, run in found]
    at, run = found[0]
    return [_with_note(run, " ".join(p for n, p in enumerate(pieces) if n != at and not p.startswith("#")))]


def _with_note(run: Run, note: str) -> Run:
    return Run(run.entry_id, run.day, run.metres, run.distance, run.seconds, run.time, run.place, note.strip())


def all_runs(entries) -> list[Run]:  # noqa: ANN001
    """Every run in `entries`, oldest first."""
    runs = [run for entry in entries for run in runs_of(entry)]
    return sorted(runs, key=lambda r: (r.day, r.entry_id))
