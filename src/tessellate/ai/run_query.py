"""Runs answered like rows of a table (L-chat-629, on L-chat-627's idea of
records read once and queried in any wording). The rows are
`run_records.all_runs`; the question is read into a `Query`: which runs (a
month or a span, a distance), what of them (every row, a count, a total, the
fastest, the longest, the first or last, a count per month), in what order,
with which columns, and in what shape (a list or a table; "just the number"
is the count shape `answer_brevity` reads for every answer, L-chat-420).

"Fastest" is by pace unless a distance is named ("fastest 5k"), then by time
among the runs of that distance (within 2%): never a sentence that is no run.
Dates and distances in the question are read by the recogniser. The answer
is the same with a model up or down (decision 75): `api/chat_extra.py`'s
exact readers run before the model is asked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from types import SimpleNamespace

from tessellate.core.calendar_words import day_said, month_said
from tessellate.ai import realise, recognise, run_records
from tessellate.ai.run_records import Run, all_runs, pace_words, time_words

#: The question is about runs: "runs", "ran", "a 5k run", "did I run", "parkrun", "PB".
_ABOUT = re.compile(
    r"\b(?:runs|ran|running|jog|jogs|jogged|jogging|parkrun|pb|personal best)\b"
    r"|\brun\b(?!\s+(?:the|a|an|this|that|it|tests?|skills?|scripts?|jobs?|code|commands?|backup|update|my\s+(?:\w+\s+)?(?:skill|script|job|tests?))\b)",
    re.I,
)
#: A question over the runs as records: a list, a table, an order, a superlative, a month count, the
#: first or last run, the total distance, how many. "How often", "how many times", "how far" and "how much did
#: I run" are the doings reader's (`composer_doings`, audit 1030 Z23), "what do I know about running"
#: the notes'; a run being told ("I ran 5k today") is no question.
_ASKS = re.compile(
    r"\b(?:list|lists|show|table|tabular|columns?|sorted|sort|order|newest|oldest|fastest|quickest|slowest|longest|furthest|"
    r"farthest|shortest|best|pb|personal best|by month|per month|each month|monthly)\b"
    r"|\b(?:my|the|your)\s+(?:first|last|latest|most recent|newest|oldest)\s+(?:\w+\s+)?run\b|\bfirst run I\b"
    r"|\b(?:all|every|which|what|my)\s+(?:of\s+my\s+)?runs\b|\bevery run\b|\bwhere (?:did|have) I (?:run|ran|been running)\b"
    r"|\b(?:number of|how many) runs\b|\bcount (?:my|the|all)\s+runs\b|\b(?:faster|quicker|slower|longer|shorter)\s+run\b", re.I)
#: Questions another reader answers: two notes side by side, a reminder, a note to write.
_NOT_MINE = re.compile(
    r"\b(?:compare|vs\.?|versus|against|remind|reminder|note that|write|plan|goal|goals|should i|tell me about|know about|summar\w*)\b"
    r"|\bhow (?:long|far|much|often)\b|\bhow many times\b"
    #: Notes asked for: "my running notes", "notes tagged running", "the newest on running" (the newest note leads).
    r"|\b(?:running|jogging|parkrun|run)\s+notes?\b|\bnotes?\s+(?:tagged|in|about|on)\b|\b(?:latest|newest|most recent)\s+(?:on|about)\b", re.I)

#: "how long was my last run" asks the time of one run, and "tell me about my runs" the runs themselves: this reader's, not the
#: doings' or the notes' (L-chat-642), though "how long" and "tell me about" are another reader's elsewhere.
_ONE = r"(?:my|the)\s+(?:first|last|latest|most recent|longest|shortest|fastest|slowest)\s+(?:\w+\s+)?run\b"
_HOW_LONG = re.compile(rf"\bhow (?:long|far) (?:was|is|were|did)\b.{{0,25}}?\b{_ONE}|\btell me about {_ONE}", re.I)
_TELL = re.compile(r"\btell me about (?:all )?(?:my|the) runs\b", re.I)

#: Runs a "tell me about my runs" needs before it reads as a log, not as the story of a note or two.
_LOG = 3
_TABLE = re.compile(r"\b(?:table|tabular|grid|spreadsheet|columns)\b", re.I)
_ORDERS = (
    (re.compile(r"\b(?:newest|latest|most recent|recent)\s+first\b|\breverse\b|\bnewest to oldest\b", re.I), "newest first"),
    (re.compile(r"\bfastest\s+first\b|\b(?:sorted|ordered|order)\s+by\s+(?:pace|speed)\b|\bby\s+pace\b", re.I), "fastest first"),
    (re.compile(r"\bslowest\s+first\b", re.I), "slowest first"),
    (re.compile(r"\b(?:longest|furthest)\s+first\b|\b(?:sorted|ordered|order)\s+by\s+distance\b|\bby\s+distance\b", re.I), "longest first"),
    (re.compile(r"\bshortest\s+first\b", re.I), "shortest first"),
    (re.compile(r"\b(?:oldest|earliest)\s+first\b|\boldest to newest\b|\b(?:date|time|chronological)\s+order\b|\bin order\b", re.I), "oldest first"),
)
_COLUMNS = (
    ("date", re.compile(r"\b(?:dates?|days?|when)\b", re.I)),
    ("distance", re.compile(r"\b(?:distances?|how far|km|kilometres|miles)\b", re.I)),
    ("time", re.compile(r"\b(?:times|time|durations?|how long)\b(?!\s+(?:order|for\b))", re.I)),
    ("pace", re.compile(r"\bpaces?\b", re.I)),
    ("place", re.compile(r"\b(?:places?|where|locations?|route)\b", re.I)),
    ("note", re.compile(r"\b(?:notes?|comments?|how it went|how i felt)\b", re.I)),
)
_HEADINGS = {"date": "Date", "distance": "Distance", "time": "Time", "pace": "Pace", "place": "Place", "note": "Note"}
#: (kind, pattern), first match wins: what of the runs is asked for.
_KINDS = (
    ("how many", re.compile(r"\bhow many runs\b", re.I)),
    ("count", re.compile(r"\bnumber of runs\b|\bcount\b", re.I)),
    ("months", re.compile(r"\b(?:by|per|each|every|a)\s+month\b|\bmonthly\b", re.I)),
    ("total", re.compile(r"\btotal distance\b|\bdistance in total\b", re.I)),
    ("fastest", re.compile(r"\b(?:fastest|faster|quickest|quicker|best|pb|personal best)\b", re.I)),
    ("slowest", re.compile(r"\b(?:slowest|slower|worst)\b", re.I)),
    ("longest", re.compile(r"\b(?:longest|longer|furthest|farthest)\b", re.I)),
    ("shortest", re.compile(r"\bshort(?:est|er)\b", re.I)),
    ("first", re.compile(r"\b(?:first|earliest)\s+(?:\w+\s+)?run\b", re.I)),
    ("last", re.compile(r"\b(?:last|latest|most recent|newest)\s+(?:\w+\s+)?run\b", re.I)),
    ("where", re.compile(r"\bwhere\b", re.I)),
)
#: Race names a distance class can be asked by.
_RACES = ((re.compile(r"\bhalf[ -]marathons?\b", re.I), 21097.5, "half marathon"), (re.compile(r"\bmarathons?\b", re.I), 42195.0, "marathon"))
_TOLERANCE = 0.02
#: The runs a count names by their days; more are only counted, and listed when asked for.
_DAYS_NAMED = 6


@dataclass
class Query:
    """A question about runs, read: rows kept, what is asked of them, and how it is said."""

    kind: str = "list"
    since: date | None = None
    until: date | None = None
    window: str = ""
    metres: float | None = None
    label: str = ""
    order: str = "oldest first"
    columns: list[str] = field(default_factory=lambda: ["date", "distance", "time"])
    table: bool = False
    #: "how long was my last run": the one run said by its time.
    how_long: bool = False


#: "Fastest 5k", "best time for 5 km", "half marathon PB": a superlative over a distance is about runs.
_BEST = re.compile(r"\b(?:fastest|quickest|slowest|best|pb|personal best)\b", re.I)


def asks_runs(question: str) -> bool:
    """True when `question` asks about the runs as records."""
    text = question or ""
    if _HOW_LONG.search(text) or _TELL.search(text):
        return True
    if _NOT_MINE.search(text) or not _ASKS.search(text):
        return False
    if _ABOUT.search(text):
        return True
    return bool(_BEST.search(text)) and (any(p.search(text) for p, _m, _l in _RACES) or any(m[0] == "length" for m in recognise.measures(text)))


def _window_words(since: date, until: date, today: date) -> str:
    whole_start = since.day == 1
    next_day = date.fromordinal(until.toordinal() + 1)
    whole_end = next_day.day == 1 or until == today
    if whole_start and whole_end and (since.year, since.month) == (until.year, until.month):
        return f"in {month_said(since, today)}"
    if whole_start and whole_end:
        return f"from {month_said(since, today)} to {month_said(until, today)}"
    return f"from {day_said(since, today)} to {day_said(until, today)}"


def _windows(question: str, now: datetime) -> list[tuple[date, date]]:
    """Each day or span the question names ("in September and October" is two)."""
    out: list[tuple[date, date]] = []
    for piece in re.split(r",|\band\b|\bor\b", question):
        for span in recognise.recognise(piece, now=now, tense="past"):
            if span.kind == "range":
                out.append((span.value[0], span.value[1]))
            elif span.kind == "date":
                out.append((span.value, span.value))
    return out


def _read_window(query: Query, question: str, now: datetime) -> None:
    found = _windows(question, now)
    if not found:
        return
    query.since, query.until = min(s for s, _u in found), max(u for _s, u in found)
    query.window = _window_words(query.since, query.until, now.date())


def _read_distance(query: Query, question: str) -> None:
    for pattern, metres, label in _RACES:
        if pattern.search(question):
            query.metres, query.label = metres, label
            return
    lengths = [m for m in recognise.measures(question) if m[0] == "length" and m[1] >= 100]
    if lengths:
        metres = lengths[0][1]
        query.metres = metres
        km = metres / 1000
        query.label = f"{km:g}k" if km >= 1 else f"{metres:g}m"


def _read_columns(query: Query, question: str) -> None:
    #: "time" in "in date order" or "so far" is no column; "when did I" asks the date, which leads anyway.
    text = re.sub(r"\b(?:date|time|chronological)\s+order\b|\bwhen did i\b|\bwhere did i\b", " ", question, flags=re.I)
    named = [name for name, pattern in _COLUMNS if pattern.search(text)]
    if named:
        query.columns = ["date"] + [n for n in named if n != "date"]


def _read_kind(query: Query, question: str) -> None:
    #: An order phrase ("newest first") is no ask for the newest run.
    text = question
    for pattern, _order in _ORDERS:
        text = pattern.sub(" ", text)
    for kind, pattern in _KINDS:
        if pattern.search(text):
            query.kind = kind
            return


def read(question: str, now: datetime) -> Query:
    """`question` read into a `Query` over the runs."""
    query = Query(table=bool(_TABLE.search(question)), how_long=bool(_HOW_LONG.search(question)))
    _read_window(query, question, now)
    _read_distance(query, question)
    _read_kind(query, question)
    if query.kind in ("total",) and query.metres is not None:
        query.metres, query.label = None, ""
    _read_columns(query, question)
    query.order = next((order for pattern, order in _ORDERS if pattern.search(question)), "oldest first")
    if query.kind == "where":
        query.columns = ["date", "place"]
    return query


def _kept(runs: list[Run], query: Query) -> list[Run]:
    out = runs
    if query.since is not None:
        out = [r for r in out if query.since <= r.day <= query.until]
    if query.metres is not None:
        out = [r for r in out if abs(r.metres - query.metres) <= query.metres * _TOLERANCE]
    if query.kind == "where":
        out = [r for r in out if r.place]
    return out


_SORTS = {
    "oldest first": (lambda r: (r.day, r.entry_id), False),
    "newest first": (lambda r: (r.day, r.entry_id), True),
    "fastest first": (lambda r: r.pace or float("inf"), False),
    "slowest first": (lambda r: r.pace or 0.0, True),
    "longest first": (lambda r: r.metres, True),
    "shortest first": (lambda r: r.metres, False),
}


def _cell(run: Run, column: str, today: date) -> str:
    if column == "date":
        return day_said(run.day, today)
    if column == "distance":
        return run.distance
    if column == "time":
        return time_words(run.seconds) or "no time"
    if column == "pace":
        return pace_words(run.pace) or "no time"
    if column == "place":
        return run.place or "no place"
    return run.note or "no note"


def _runs_word(n: int) -> str:
    return f"{n} run" if n == 1 else f"{n} runs"


def _rows(runs: list[Run], query: Query, today: date) -> str:
    key, reverse = _SORTS[query.order]
    ordered = sorted(runs, key=key, reverse=reverse)
    lead = _runs_word(len(ordered)) + (" with a place" if query.kind == "where" else "") + (f" {query.window}" if query.window else "")
    lead += f", {query.order}:"
    cells = [[_cell(r, c, today) for c in query.columns] for r in ordered]
    if query.table:
        head = "| " + " | ".join(_HEADINGS[c] for c in query.columns) + " |"
        rule = "| " + " | ".join("---" for _c in query.columns) + " |"
        return "\n".join([lead, "", head, rule] + ["| " + " | ".join(row) + " |" for row in cells])
    return "\n".join([lead] + ["- " + ", ".join(row) for row in cells])


def _count(runs: list[Run], query: Query) -> str:
    return _runs_word(len(runs)) + (f" {query.window}" if query.window else "") + "."


def _how_many(runs: list[Run], query: Query, today: date) -> str:
    """"How many runs did I do": the doings reader's own sentence, "You ran twice in November, on 3 November (10 km) and ...",
    over every note, where that reader has only the notes the search found (L-chat-3671)."""
    n, ordered = len(runs), sorted(runs, key=lambda r: r.day)
    line = f"You ran { {1: 'once', 2: 'twice'}.get(n, realise.count_word(n) + ' times') }" + (f" {query.window}" if query.window else "")
    return line + (f", on {realise.listed([f'{day_said(r.day, today)} ({r.distance})' for r in ordered])}." if n <= _DAYS_NAMED else ".")


def _km(metres: float) -> str:
    return f"{round(metres / 1000, 1):g} km"


def _total(runs: list[Run], query: Query) -> str:
    total = sum(r.metres for r in runs)
    return f"{_km(total)} in {_runs_word(len(runs))}" + (f" {query.window}" if query.window else "") + "."


def _months(runs: list[Run], query: Query, today: date) -> str:
    counts: dict[tuple[int, int], int] = {}
    for run in sorted(runs, key=lambda r: r.day):
        counts[(run.day.year, run.day.month)] = counts.get((run.day.year, run.day.month), 0) + 1
    names = [(month_said(date(y, m, 1), today), n) for (y, m), n in counts.items()]
    if query.table:
        return "\n".join(["Runs by month:", "", "| Month | Runs |", "| --- | --- |"] + [f"| {name} | {n} |" for name, n in names])
    return "\n".join(["Runs by month:"] + [f"- {name}: {n}" for name, n in names])


def _one(run: Run, kind: str, query: Query, today: date) -> str:
    """The one run a superlative or first or last picks, in the house line
    "1 November: 10 km in 58 minutes (5:48 a km)" (`composer_tally`), and why it was picked."""
    if query.how_long and run.time and kind not in ("fastest", "slowest"):
        return f"You ran {run.distance} on {day_said(run.day, today)} in {run.time}, your {kind} run."
    line = f"{day_said(run.day, today)}: {run.distance}" + (f" in {run.time}" if run.time else "")
    within = f" {query.window}" if query.window else ""
    if kind in ("fastest", "slowest") and query.label:
        return f"{line}, your {kind} {query.label}{within}."
    if kind in ("fastest", "slowest"):
        return f"{line} ({pace_words(run.pace)}), the {kind} pace{within}."
    if kind in ("longest", "shortest"):
        return f"{line}, your {kind} run{within}."
    return f"{line}, your {kind} run{within}."


def _pick(runs: list[Run], kind: str) -> Run | None:
    timed = [r for r in runs if r.seconds]
    if kind in ("fastest", "slowest"):
        if not timed:
            return None
        by = (lambda r: r.seconds) if len({round(r.metres, -2) for r in timed}) == 1 else (lambda r: r.pace)
        return min(timed, key=by) if kind == "fastest" else max(timed, key=by)
    if kind in ("longest", "shortest"):
        return max(runs, key=lambda r: r.metres) if kind == "longest" else min(runs, key=lambda r: r.metres)
    ordered = sorted(runs, key=lambda r: (r.day, r.entry_id))
    return ordered[0] if kind == "first" else ordered[-1]


def say(runs: list[Run], query: Query, today: date) -> str:
    """The answer `query` asks for over `runs`, in its shape."""
    kept = _kept(runs, query)
    if query.kind == "count":
        return _count(kept, query)
    if not kept:
        return f"No runs{' ' + query.window if query.window else ''}{' of ' + query.label if query.label else ''}."
    if query.kind == "how many":
        return _how_many(kept, query, today)
    if query.kind == "total":
        return _total(kept, query)
    if query.kind == "months":
        return _months(kept, query, today)
    if query.kind in ("list", "where"):
        return _rows(kept, query, today)
    pick = _pick(kept, query.kind)
    if pick is None:
        return f"No run{' ' + query.window if query.window else ''} has a time."
    return _one(pick, query.kind, query, today)


def answer(entries, question: str, now: datetime) -> str | None:  # noqa: ANN001
    """The answer to `question` over the runs in `entries`; None when it is
    no question about runs, or the notes hold no run."""
    if not asks_runs(question):
        return None
    runs = all_runs(entries)
    #: "tell me about my runs" over one or two notes is those notes' story (the notes' reader), over a log it is the rows.
    if not runs or (_TELL.search(question) and len(runs) < _LOG):
        return None
    return say(runs, read(question, now), now.date())


#: The run's own answers: one run picked by pace, distance or date, a count, the months, the places.
_OWN = frozenset({"count", "how many", "months", "where", "fastest", "slowest", "first", "last", "longest", "shortest"})


def owns(question: str, q: object, now: datetime) -> bool:
    """Whether this module answers a runs question in the run's own words rather than the engine:
    no clause only the engine reads (a sort, a filter, a sum, a group, a limit), or one run or a
    count asked for ("number of runs in total" counts, though the engine reads "total" as a sum)."""
    if getattr(q, "table", "") != "runs" or not asks_runs(question):
        return False
    kind = read(question, now).kind
    general = any(getattr(q, k, None) for k in ("limit", "offset", "sort", "group", "agg", "where", "join"))
    return not general or (kind in _OWN and not getattr(q, "limit", 0) and not getattr(q, "where", ()))


def _made(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value or "")[:19])
    except ValueError:
        return None


def rows(notes: list[dict]) -> list[dict]:
    """The runs in the notes as the shared reader's rows (`composer_sources.RUNS`), oldest first."""
    entries = [SimpleNamespace(id=n.get("id"), content=n.get("content") or "", created_at=_made(n.get("created_at")), tags=n.get("tags") or [])
               for n in notes if not n.get("archived") and not n.get("draft")]
    return [{"date": run.day, "distance": round(run.metres / 1000, 2) if run.metres else None, "time": run.time,
             "pace": run_records.pace_words(run.pace) if run.pace else "", "place": run.place, "note": run.note,
             "_note": run.entry_id, "_link": f"[**{run.distance or 'Run'}**](#/notes/{run.entry_id})"} for run in run_records.all_runs(entries)]
