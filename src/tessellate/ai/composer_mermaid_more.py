"""A kanban, an XY chart, a quadrant or a sequence diagram of the notebook, with no model (L-chat-414).

The owner, 2026-12-07: "the ask, chat and agent need to be able to answer to and comply to absolutely every exact
and detailed and specific request". `composer_mermaid` draws a flowchart, timeline or mind map; these four are the
kinds the vendored Mermaid also draws that a notebook's own data has:

- **kanban** ("make a kanban of my tasks"): every checklist box, To do, Doing (a box marked "in progress" or
  "doing") and Done; a note whose headings are those columns keeps them;
- **xychart** ("chart my runs by week"): the measure the subject's notes give (km, £, hours), summed a week, month,
  day or year, empty periods kept; a dated line ("2 Jul: 5 km") is its own point; with no measure, the notes counted;
- **quadrant** ("a quadrant of my projects by effort and value"): each note, or each line of a list, that scores
  both ("Effort: 2/5", "value high", "effort 8"), placed by the two;
- **sequence** ("a sequence diagram of the login steps in my note"): the note's steps, a participant each actor ("The
  app sends the code to the server"), or a dialogue's speakers ("Me: ...").

Asked and not drawable, the answer is one line that says why, never a different diagram. Readers run on at most
`composer_mermaid.INPUT_CHARS` of a note; writers are `composer_mermaid_more_kinds`.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from tessellate.ai import composer_mermaid as cm
from tessellate.ai import composer_mermaid_more_kinds as kinds
from tessellate.core.lazyre import lazy_compile

_LEAD = r"^\W*(?:(?:please|pls|can you|could you|would you|will you|hey|ok|okay|so|now|and|just)[, ]+)*"
_VERB = r"(?:make|draw|create|build|generate|give|show|render|sketch|put|turn|convert|plot|map out|lay out|set up|do)"
_NOUN = (
    r"(?:kanban(?:\s+boards?)?|task\s+boards?|quadrant(?:\s+(?:charts?|diagrams?|graphs?|plots?))?"
    r"|(?:priority|eisenhower|2\s?x\s?2|two[- ]by[- ]two)\s+(?:matrix|matrices|grid|chart)|sequence\s+(?:diagrams?|charts?))"
)
_ASK = lazy_compile(
    rf"{_LEAD}(?:(?:{_VERB}(?:\s+(?:me|us))?\s+)?(?:a|an|the|my|one)\s+(?:[\w-]+\s+)?(?P<a>{_NOUN})\s+(?:of|for|from|with|showing|on|about|by)\b"
    rf"|{_VERB}\b(?P<what>[^.?!\n]{{0,60}}?)\s(?:as|into|to)\s+(?:a|an)\s+(?:[\w-]+\s+)?(?P<b>{_NOUN})\b"
    rf"|(?P<c>{_NOUN})\s+(?:of|for|from)\b)",
    re.I,
)
_PER = r"(?:(?:by|per|each|every|a)\s+(?P<per>day|week|month|year)|(?P<ly>daily|weekly|monthly|yearly))"
_XY_NOUN = r"(?:xy\s?-?charts?|x-y charts?|(?:bar|line|column)\s+(?:charts?|graphs?)|charts?|graphs?|plots?)"
_XY = lazy_compile(
    rf"{_LEAD}(?:(?:chart|graph|plot|track)\s+(?P<s1>[^.?!\n]{{1,60}}?)"
    rf"|(?:{_VERB}(?:\s+(?:me|us))?\s+)?(?:a|an|the|my)\s+{_XY_NOUN}\s+(?:of|for|showing)\s+(?P<s2>[^.?!\n]{{1,60}}?))\s+{_PER}\W*$",
    re.I,
)
#: Words of a request that are not its subject.
_FILLER = frozenset("my the all of a an our your me in on from with this that".split())
#: The counted charts' subjects ("chart my notes by month"): `routes_vision.question_chart` draws those.
_COUNTED = frozenset("notes note entries entry tags tag categories category things items".split())
_TASK_WORDS = frozenset("tasks task todos todo to-dos to-do to do jobs job items item checklists checklist lists list open things chores".split())
_STEP_WORDS = frozenset("steps step note notes process flow".split())
_IRREGULAR = {"run": ("ran",), "swim": ("swam",), "ride": ("rode",), "write": ("wrote",), "read": ("read",), "spend": ("spent",), "sleep": ("slept",)}


def asks(question: str) -> str | None:
    """The kind asked for ("kanban", "xychart", "quadrant", "sequence"), else None."""
    text = " ".join((question or "").split())
    if not text or cm._QUESTION.search(text):  # noqa: SLF001  # the diagrams' one reading of a question
        return None
    found = _ASK.match(text)
    if found:
        noun = (found.group("a") or found.group("b") or found.group("c")).lower()
        return "kanban" if re.search(r"kanban|task", noun) else "sequence" if noun.startswith("sequence") else "quadrant"
    charted = _XY.match(text)
    if charted:
        words = set(_words(charted.group("s1") or charted.group("s2")))
        return "xychart" if words and not words <= _COUNTED else None
    return None


# --- the subject -------------------------------------------------------------------------------


def _words(text: str, also: frozenset = frozenset()) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9'-]*", (text or "").lower()) if w not in _FILLER and w not in also]


def _stems(words: list[str]) -> list[str]:
    """Each word's stem ("runs" to "run", "projects" to "proje"), and its irregular past ("ran")."""
    out = []
    for word in words:
        stem = re.sub(r"(?:ing|es|s)$", "", word) if len(word) > 4 else re.sub(r"s$", "", word)
        stem = stem[:5] if len(stem) > 5 else stem
        if len(stem) >= 3:
            out.append(stem)
            out += [rf"{past}\b" for past in _IRREGULAR.get(stem, ())]
    return out


def _says(note: dict, stems: list[str]) -> bool:
    said = " ".join([str(note.get("title") or ""), str(note.get("content") or "")[: cm.INPUT_CHARS], " ".join(map(str, note.get("tags") or []))])
    return any(re.search(rf"\b{stem}", said, re.I) for stem in stems)


def _after(question: str, cut: str = "") -> str:
    """The words after "of", "for" or "from" (up to `cut`), the subject as said."""
    said = " ".join(question.split())  # one space between words, so no run of spaces is read two ways (CodeQL ReDoS)
    found = re.search(rf"\b(?:of|for|from|showing|about) (.+?)(?:{cut}|$)", said, re.I) if cut else re.search(r"\b(?:of|for|from|showing|about) (.+)$", said, re.I)
    return found.group(1).rstrip("?.!").strip() if found else ""


def _name(note: dict) -> str:
    from tessellate.ai import composer_write

    return str(note.get("title") or "").strip() or composer_write.note_name(note, size=cm.NAME_CHARS)


#: A line the readers look at: a card, a score or a step is short, and the cap bounds every pattern's work (CodeQL).
LINE_CHARS = 400


def _lines(note: dict) -> list[str]:
    return [line[:LINE_CHARS] for line in str(note.get("content") or "")[: cm.INPUT_CHARS].replace("\r\n", "\n").split("\n")]


def _reply(text: str) -> dict:
    return {"text": text, "grounding": [], "answered": True, "shape": "diagram", "next": []}


def _drawn(lead: str, source: str) -> dict:
    return _reply(f"{lead}\n\n```mermaid\n{source.rstrip()}\n```")


def _count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


_BY_RULE = "drawn by plain rule with no model"


# --- kanban ------------------------------------------------------------------------------------

_BOX = re.compile(r"^\s{0,12}(?:[-*+]|\d{1,3}[.)])\s+\[([ xX])\]\s+(\S.*)$")
_BULLET = re.compile(r"^\s{0,12}(?:[-*+]|\d{1,3}[.)])\s+(\S.*)$")
_DOING = re.compile(r"\s*[(\[]?\b(?:in progress|doing|started|underway|wip)\b[)\]]?\s*", re.I)
_COLUMN = (("To do", r"to ?-?do|todo|backlog|next|open"), ("Doing", r"doing|in progress|started|underway|wip"), ("Done", r"done|finished|complete[d]?"))


def _column_of(heading: str) -> str | None:
    bare = re.sub(r"^\s{0,3}#{1,6}\s+", "", heading).strip(" :").lower()
    return next((name for name, pattern in _COLUMN if re.fullmatch(pattern, bare)), None)


def _cards(note: dict) -> dict[str, list[str]]:
    """A note's cards by column: its boxes, and the plain bullets under a column heading."""
    found: dict[str, list[str]] = {name: [] for name, _p in _COLUMN}
    under = None
    for raw in _lines(note):
        line = raw.rstrip()
        if re.match(r"^\s{0,3}#{1,6}\s", line) or (line and not line.startswith((" ", "-", "*", "+")) and line.endswith(":")):
            under = _column_of(line.rstrip(":"))
            continue
        box = _BOX.match(line)
        if box:
            words = box.group(2)
            column = "Done" if box.group(1) != " " else "Doing" if _DOING.search(words) else under or "To do"
            found[column].append(_DOING.sub(" ", words).strip())
        elif under and (bullet := _BULLET.match(line)):
            found[under].append(bullet.group(1))
    return found


def _kanban(question: str, notes: list[dict]) -> dict:
    said = " ".join(_words(_after(question), _TASK_WORDS))
    stems = _stems(said.split())
    columns: dict[str, list[str]] = {name: [] for name, _p in _COLUMN}
    holders = 0
    for note in notes:
        if stems and not _says(note, stems):
            continue
        cards = _cards(note)
        holders += any(cards.values())
        for name in columns:
            columns[name] += cards[name]
    total = sum(len(c) for c in columns.values())
    on = f" on {said}" if said else ""
    if not total:
        return _reply(f"There are no checklist items in your notes{on}, so there is no kanban board to draw: a task is a line that starts with - [ ].")
    tally = ", ".join(f"{len(cards)} {name.lower()}" for name, cards in columns.items() if cards)
    lead = f"Here {'is' if total == 1 else 'are'} your {_count(total, 'task')} from {_count(holders, 'note')}{on} as a kanban board, {_BY_RULE}: {tally}."
    return _drawn(lead, kinds.kanban([(name, cards) for name, cards in columns.items() if cards]))


# --- XY chart ----------------------------------------------------------------------------------


def _day(note: dict) -> date | None:
    found = cm._note_day(note)  # noqa: SLF001  # the diagrams' one reading of a note's day
    return found.date() if isinstance(found, datetime) else found


def _line_day(line: str, year: int) -> date | None:
    found = cm._DATE.search(line)  # noqa: SLF001
    if not found:
        return None
    y, m, d, _i = cm._sort_key(found.group(0), 0)  # noqa: SLF001
    try:
        return date(y or year, m, d) if m and d else None
    except ValueError:
        return None


def _points(notes: list[dict]) -> list[tuple[date, dict[str, float], int]]:
    """(day, measures, which note) a dated line with a measure, else one a note by the day it was written."""
    from tessellate.ai import composer_graph

    out = []
    for at, note in enumerate(notes):
        day = _day(note)
        year = (day or cm.user_today()).year
        dated = [(when, measured, at) for line in _lines(note) if (measured := composer_graph._measures(line)) and (when := _line_day(line, year))]  # noqa: SLF001
        if dated:
            out += dated
        elif day:
            out.append((day, composer_graph._measures(str(note.get("content") or "")[: cm.INPUT_CHARS]), at))  # noqa: SLF001
    return out


def _unit(question: str, points: list[tuple[date, dict[str, float], int]]) -> str | None:
    from tessellate.ai import composer_graph

    have: dict[str, int] = {}
    for _d, measured, _n in points:
        for unit in measured:
            have[unit] = have.get(unit, 0) + 1
    for pattern, units in composer_graph._WANTS:  # noqa: SLF001
        if pattern.search(question) and (named := next((u for u in units if have.get(u)), None)):
            return named
    return max(have.items(), key=lambda kv: kv[1])[0] if have else None


def _period_start(day: date, per: str) -> date:
    if per == "week":
        return day - timedelta(days=day.weekday())
    if per == "month":
        return day.replace(day=1)
    return day.replace(month=1, day=1) if per == "year" else day


def _next_period(day: date, per: str) -> date:
    if per == "month":
        return (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    if per == "year":
        return day.replace(year=day.year + 1)
    return day + timedelta(days=7 if per == "week" else 1)


def _period_label(day: date, per: str, one_year: bool) -> str:
    month = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[day.month - 1]
    if per == "year":
        return str(day.year)
    if per == "month":
        return month if one_year else f"{month} {day.year}"
    return f"{day.day} {month}" if one_year else f"{day.day} {month} {day.year}"


_LY = {"daily": "day", "weekly": "week", "monthly": "month", "yearly": "year"}


def _totals(points: list[tuple[date, dict[str, float], int]], unit: str | None, per: str) -> dict[date, float]:
    """The unit summed (or the notes counted, with no unit) for each period that has any."""
    totals: dict[date, float] = {}
    for day, measured, _n in points:
        if unit is None or unit in measured:
            start = _period_start(day, per)
            totals[start] = totals.get(start, 0) + (measured[unit] if unit else 1)
    return totals


def _periods(totals: dict[date, float], per: str) -> list[date]:
    """Every period from the first to the last, empty ones too, the last MAX_BARS of them."""
    periods = [min(totals)]
    while periods[-1] < max(totals):
        periods.append(_next_period(periods[-1], per))
    return periods[-kinds.MAX_BARS:]


def _xychart(question: str, notes: list[dict]) -> dict:
    found = _XY.match(" ".join(question.split()))
    said = " ".join(_words(found.group("s1") or found.group("s2")))
    per = (found.group("per") or _LY[found.group("ly").lower()]).lower()
    chosen = [n for n in notes if (n.get("content") or "").strip() and _says(n, _stems(said.split()))]
    points = _points(chosen)
    if not points:
        return _reply(f"None of your notes are on {said} with a day to place them by, so there is nothing to chart by {per}.")
    unit = _unit(question, points)
    totals = _totals(points, unit, per)
    periods = _periods(totals, per)
    one_year = len({p.year for p in periods}) == 1
    labels = [_period_label(p, per, one_year) for p in periods]
    line = bool(re.search(r"\b(?:line|trend)\b", question, re.I))
    title = f"{said[:1].upper() + said[1:]} by {per}" + (f" ({unit})" if unit else "")
    source = kinds.xychart(title, unit or "notes", labels, [totals.get(p, 0) for p in periods], line=line)
    return _drawn(_xy_lead(said, per, unit, points), source)


def _xy_lead(said: str, per: str, unit: str | None, points: list[tuple[date, dict[str, float], int]]) -> str:
    if not unit:
        return f"Here is a chart of your {said} by {per}, {_BY_RULE}: no note on {said} gives a measure with a unit, so this counts the notes each {per}."
    noted = len({at for _d, measured, at in points if unit in measured})
    return f"Here is a chart of your {said} by {per}, the {unit} summed from {_count(noted, 'note')} on {said}, {_BY_RULE}."


# --- quadrant ----------------------------------------------------------------------------------

_LEVELS = {"very low": 0.1, "tiny": 0.1, "low": 0.25, "small": 0.25, "medium": 0.5, "mid": 0.5, "moderate": 0.5, "high": 0.75, "big": 0.75, "large": 0.75, "very high": 0.9, "huge": 0.9}
_LEVEL = r"(?:very low|very high|tiny|low|small|medium|mid|moderate|high|big|large|huge)"


def _score(axis: str, text: str) -> tuple[float, float | None] | None:
    """(value, out of) an axis is given in `text`: "effort: 2/5", "value 80%", "effort high", "high effort"; out of
    None for a bare number (scaled later against the others)."""
    word = re.escape(axis[:5].lower())
    found = re.search(rf"\b{word}\w{{0,12}}\s{{0,3}}(?:(?:is|=|:|-|of)\s{{0,3}})?(?:(\d+(?:\.\d+)?)\s{{0,3}}(?:(/|out of)\s{{0,3}}(\d+(?:\.\d+)?)|(%))?|(?P<lv>{_LEVEL})\b)", text, re.I)
    if found and found.group(1):
        value = float(found.group(1))
        return (value, float(found.group(3))) if found.group(3) else (value, 100.0) if found.group(4) else (value, None)
    if found and found.group("lv"):
        return _LEVELS[found.group("lv").lower()], 1.0
    before = re.search(rf"\b(?P<lv>{_LEVEL})[\s-]{{1,3}}{word}", text, re.I)
    return (_LEVELS[before.group("lv").lower()], 1.0) if before else None


def _scored(notes: list[dict], x: str, y: str) -> tuple[list[tuple[str, tuple, tuple]], list[str]]:
    """([(name, x score, y score)], the names of the notes with neither)."""
    placed, left = [], []
    for note in notes:
        rows = [(line, sx, sy) for line in _lines(note) if (sx := _score(x, line)) and (sy := _score(y, line))]
        if len(rows) >= 2:
            for line, sx, sy in rows:
                head = re.split(rf"\s*[:(,-]\s*|\s+(?={re.escape(x[:5])}|{re.escape(y[:5])})", _BULLET.sub(r"\1", line).strip(), maxsplit=1, flags=re.I)[0]
                placed.append((head.strip(" .") or _name(note), sx, sy))
            continue
        text = str(note.get("content") or "")[: cm.INPUT_CHARS]
        sx, sy = _score(x, text), _score(y, text)
        if sx and sy:
            placed.append((_name(note), sx, sy))
        else:
            left.append(_name(note))
    return placed, left


def _scale(scores: list[tuple[float, float | None]]) -> list[float]:
    """Each score from 0 to 1: by its own "out of", else against the round ceiling (1, 5, 10, 100) of the bare ones."""
    bare = max([v for v, of in scores if of is None], default=1.0)
    ceiling = next((c for c in (1, 5, 10, 100) if bare <= c), bare)
    return [min(1.0, v / (of or ceiling)) if (of or ceiling) else 0.0 for v, of in scores]


def _quadrant_axes(question: str) -> tuple[str, str]:
    """The two axes asked ("by effort and value"), else urgency and importance for a priority ask, else effort and value."""
    said = " ".join(question.split()).rstrip(" ?.!,;:-")  # the end trimmed first, so the tail is read one way (CodeQL ReDoS)
    axes = re.search(r"\bby ([a-z][\w-]*(?: [a-z][\w-]*)?) (?:and|&|vs\.?|versus) ([a-z][\w-]*(?: [a-z][\w-]*)?)$", said, re.I)
    if axes:
        return axes.group(1).lower(), axes.group(2).lower()
    return ("urgency", "importance") if re.search(r"priority|eisenhower", question, re.I) else ("effort", "value")


def _left_out(left: list[str], x: str, y: str) -> str:
    if not left:
        return ""
    return f" Left out, with no {x} or {y}: {', '.join(left[:6])}" + (f" and {len(left) - 6} more." if len(left) > 6 else ".")


def _quadrant(question: str, notes: list[dict]) -> dict:
    x, y = _quadrant_axes(question)
    said = " ".join(_words(_after(question, " by ")))
    stems = _stems(said.split())
    on = [n for n in notes if (n.get("content") or "").strip() and (not stems or _says(n, stems))]
    placed, left = _scored(on, x, y)
    if not placed:
        where = f"your notes on {said}" if said and on else "your notes"
        return _reply(f"None of {where} gives both {x} and {y}, so there is nothing to place: write each as '{x.capitalize()}: 3/5, {y.capitalize()}: 4/5'.")
    xs, ys = _scale([sx for _n, sx, _y in placed]), _scale([sy for _n, _x, sy in placed])
    points = [(name, px, py) for (name, _x, _y), px, py in zip(placed, xs, ys, strict=True)]
    said = said or "notes"
    title = f"{said[:1].upper() + said[1:]} by {x} and {y}"
    lead = f"Here {'is' if len(points) == 1 else 'are'} {len(points)} of your {said} by {x} and {y} as a quadrant chart, {_BY_RULE}."
    return _drawn(lead + _left_out(left, x, y), kinds.quadrant(title, x, y, points))


# --- sequence ----------------------------------------------------------------------------------

_SPEAKER = re.compile(r"^([A-Z][\w'.-]{0,20}(?: [A-Z][\w'.-]{0,20}){0,2}):\s+(\S.*)$")
_ARROW = re.compile(r"^(?:[-*+]\s+)?([\w' ]{1,30}?)\s*(?:->>?|→|=>)\s*([\w' ]{1,30}?)\s*:\s*(\S.*)$")
_ACTS = (
    "sends|enters|types|clicks|taps|presses|submits|posts|asks|requests|calls|checks|verifies|validates|looks up|finds|"
    "returns|replies|responds|answers|redirects|shows|displays|opens|loads|creates|stores|saves|sets|gets|receives|"
    "logs|signs|fills|forwards|passes|issues|generates|emails|texts|notifies|tells|hashes|compares|reads|writes|"
    "fetches|queries|accepts|rejects|grants|denies|lets|gives|confirms|starts|ends|waits|sees|chooses|picks|uploads"
)
#: Names are read case-sensitively ("Anna sends"), the rest of the step in any case.
_STEP = re.compile(
    rf"^(?i:then|next|first|finally|after that|and)?[,\s]*(?P<who>(?i:the|a|an|your|my|our)\s+[\w'-]+(?:\s[\w'-]+)?|[A-Z][\w'-]*(?:\s[A-Z][\w'-]*)?|(?i:i|you|we))"
    rf"\s+(?P<act>(?i:{_ACTS}))\b(?P<rest>.*)$"
)
_REPLY = re.compile(r"^(?:returns|replies|responds|answers|redirects)\b|^sends\b.*\bback\b", re.I)
_TOWARD = re.compile(r"\b(?:to|with|from|on|into|at|via|for)\s+(?:the|a|an|your|my|our)?\s*([\w'-]+(?:\s[\w'-]+)?)", re.I)


def _key(who: str) -> str:
    return re.sub(r"^(?:the|a|an|your|my|our)\s+", "", who.strip().lower()).rstrip("s")


def _dialogue(note: dict) -> tuple[list[str], list[tuple[int, int, str, bool]]] | None:
    said = [(m.group(1), m.group(2)) for m in (_SPEAKER.match(line.strip()) for line in _lines(note)) if m]
    names = list(dict.fromkeys(who for who, _w in said))
    if len(said) < 2 or len(names) < 2:
        return None
    sent = []
    for at, (who, words) in enumerate(said):
        ahead = next((w for w, _x in said[at + 1:] if w != who), None) or next((w for w, _x in reversed(said[:at]) if w != who), who)
        sent.append((names.index(who), names.index(ahead), words, False))
    return names, sent


def _arrows(note: dict) -> tuple[list[str], list[tuple[int, int, str, bool]]] | None:
    rows = [m for m in (_ARROW.match(line.strip()) for line in _lines(note)) if m]
    if len(rows) < 2:
        return None
    names = list(dict.fromkeys(name.strip() for m in rows for name in (m.group(1), m.group(2))))
    return names, [(names.index(m.group(1).strip()), names.index(m.group(2).strip()), m.group(3), False) for m in rows]


_PRONOUN = {"i": "Me", "you": "You", "we": "We"}


def _actor(step: str) -> tuple[str, str]:
    """(who, what they do) of a step; a step with no actor ("Type the password") is the reader's."""
    hit = _STEP.match(step.strip())
    if not hit:
        return "You", step.strip()
    who = hit.group("who")
    who = _PRONOUN.get(who.lower()) or who[:1].upper() + who[1:]
    return who, (hit.group("act") + hit.group("rest")).strip()


def _toward(words: str, who: str, keys: list[str]) -> int | None:
    """The participant a step names as its target ("sends the code to the server"), not the actor itself."""
    return next((keys.index(_key(t)) for t in _TOWARD.findall(words) if _key(t) in keys and _key(t) != _key(who)), None)


def _stepped(note: dict) -> tuple[list[str], list[tuple[int, int, str, bool]]] | None:
    """A participant each actor of the steps; a message a step, to whom it names, else to the next step's actor."""
    found = cm.steps(str(note.get("content") or ""))
    if not found:
        return None
    read = [_actor(step) for step in found]
    names: dict[str, str] = {}
    for who, _w in read:
        names.setdefault(_key(who), who)
    keys = list(names)
    sent = []
    for at, (who, words) in enumerate(read):
        me = keys.index(_key(who))
        named = _toward(words, who, keys)
        if named is None:
            ahead = next((_key(w) for w, _x in read[at + 1: at + 2]), None)
            named = keys.index(ahead) if ahead is not None else (0 if me else me)
        sent.append((me, named, words[:1].upper() + words[1:], bool(_REPLY.search(words))))
    return [names[k] for k in keys], sent


def _subject(question: str) -> str:
    """What the sequence ask names ("the login steps"), without "in my notes"."""
    found = _ASK.match(" ".join(question.split()))
    subject = (found.group("what") or _after(question)) if found else ""
    return re.sub(r" (?:in|from|on) (?:my|the|this) notes?$| notes?$", "", " ".join(subject.split()), flags=re.I)


def _sequence_note(question: str, notes: list[dict], open_id: int | None) -> tuple[dict | None, str]:
    subject = _subject(question)
    said = " ".join(_words(subject))
    stems = _stems(_words(subject, _STEP_WORDS))
    opened = next((n for n in notes if open_id and n.get("id") == open_id), None)
    if opened and (not stems or re.search(r"\b(?:this|it|the open)\b", question, re.I)):
        return opened, said
    hits = [(sum(1 for s in stems if re.search(rf"\b{s}", _name(n), re.I)) * 2 + sum(1 for s in stems if _says(n, [s])), n) for n in notes]
    best = max(hits, key=lambda h: h[0], default=(0, None))
    return (best[1] if best[0] else opened), said


def _sequence(question: str, notes: list[dict], open_id: int | None = None) -> dict:
    note, said = _sequence_note(question, notes, open_id)
    if note is None:
        return _reply(f"None of your notes is on {said or 'that'}, so there is nothing to draw as a sequence.")
    name = _name(note)
    read = _arrows(note) or _dialogue(note) or _stepped(note)
    if read is None:
        return _reply(f"{name} has no steps or dialogue lines to draw as a sequence: number the steps, or write who says each line.")
    names, sent = read
    if len(names) < 2:
        return _reply(f"The steps in {name} name only one actor, so there is no exchange to draw: write who does each step, as in 'The app sends the code to the server'.")
    lead = f"Here is {name} as a sequence diagram, {_count(len(sent), 'message')} between {_count(len(names), 'participant')}, {_BY_RULE}."
    return _drawn(lead, kinds.sequence(names, sent))


# --- the door ----------------------------------------------------------------------------------


def answer(question: str, notes: list[dict], *, open_id: int | None = None) -> dict | None:
    """The diagram asked for, built from `notes` (the notebook), or one line why not; None when none of the four
    kinds is asked for. The shape of a composed result, with no grounding rows: the diagram quotes the notes' words."""
    kind = asks(question)
    if kind is None:
        return None
    live = [n for n in notes if not n.get("archived") and (n.get("content") or "").strip()]
    if kind == "kanban":
        return _kanban(question, live)
    if kind == "xychart":
        return _xychart(question, live)
    if kind == "quadrant":
        return _quadrant(question, live)
    return _sequence(question, live, open_id)


def drafted(instruction: str, sources: list[dict] | None) -> tuple[str, str] | None:
    """The Writing room's pass for these kinds (L-chat-425): (the fenced diagram, the line to say), or ("", why)
    when asked for and not drawable; None when `instruction` asks for none of the four."""
    drawn = answer(instruction, list(sources or []))
    if drawn is None:
        return None
    lead, fence, source = drawn["text"].partition("\n\n```mermaid")
    return ("```mermaid" + source, lead) if fence else ("", lead)
