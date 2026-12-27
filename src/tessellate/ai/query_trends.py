"""Trends and vague gaps, answered from the rows the table reader keeps (`query_kinds.Book`, L-chat-7402): "are my notes
getting longer", "am I writing more or less each month", "how do my goals compare", "what are my notes missing", "what have
I left unfinished", "who do I have the most details for", "longest title", "3 random notes about travel".

Each is plain arithmetic over those rows, so private, binned and archived things are in none of it, and every figure said is
shown beside what it is of. A question here names no field, so `query_read` has no condition to read; a phrase naming the
notes ("my gym notes") is still read by `query_answer`, one reader for which notes are meant."""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import query_answer, query_kinds, query_run, query_trends_more, realise
from tessellate.ai.query_read import Plan
from tessellate.core.lazyre import lazy_compile

Book = query_kinds.Book


@dataclass(frozen=True)
class Told:
    text: str
    next: list[str] = field(default_factory=list)


def _n(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def _link(row: dict) -> str:
    title = str(row["_title"]).replace("[", "(").replace("]", ")")
    return f"[{title}]({row['_open']})"


def _some(rows: list[dict], most: int = 4) -> str:
    named = [_link(r) for r in rows[:most]]
    return ", ".join(named) + f" and {len(rows) - most} more" if len(rows) > most else realise.listed(named)


def _table(head: tuple[str, ...], rows: list[tuple]) -> str:
    cells = [head, ("---",) * len(head), *rows]
    return "\n".join("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |" for row in cells)


def _notes_of(phrase: str, book: Book) -> tuple[list[dict], str] | None:
    """(the notes a phrase names, how to say them), or None when it names none this reader knows."""
    phrase = " ".join(phrase.split())
    if re.fullmatch(r"(?:(?:my|the|all|of)\s+)*(?:notes|entries|notebook|writing)", phrase, re.I):
        return book.rows("note"), "notes"
    for said in (phrase, re.sub(r"^(?:(?:my|the|all|of)\s+)*(.+?)\s+(notes|entries)$", r"notes about \1", phrase, flags=re.I)):
        plan = query_answer.understood(said, book)
        if isinstance(plan, Plan) and plan.kind == "note" and not (plan.agg or plan.group or plan.sides):
            return query_run.run(plan, book).rows, query_kinds.noun_of(plan.conds, "notes")
    return None


# --- longer or shorter, more or fewer ----------------------------------------------------------

_LATELY = r"(?: (?:over time|lately|recently|now|nowadays|these days|this year|each month|every month|month by month|by the month|over the (?:months|year)|with time|as time goes on|than (?:i used to|they used to(?: be)?|before|they were)))*"
_UP = r"longer|wordier|bigger|more detailed"
_DOWN = r"shorter|briefer|smaller|less detailed"
_LENGTH = lazy_compile(rf"^(?:(?:are|is|r|have|has|do|did) )?(?P<x>(?:my|the) .*?\b(?:notes|entries|writing)) (?:(?:been )?(?:getting|gettin|becoming|got|gotten|become|growing|get)) (?:any |much |a bit )?(?P<way>{_UP}|{_DOWN})(?: or (?:{_UP}|{_DOWN}))?{_LATELY}$", re.IGNORECASE)
_LENGTH_I = lazy_compile(rf"^(?:am i|have i been|do i) (?:writing|write|making|make|taking|take) (?P<way>{_UP}|{_DOWN})(?: or (?:{_UP}|{_DOWN}))? (?P<x>notes|entries){_LATELY}$", re.IGNORECASE)
_AMOUNT = lazy_compile(
    rf"^(?:am i|have i been|do i) (?P<verb>writing|write|noting|capturing|journall?ing|saving|adding|making|taking|setting|tagging|linking|tag|link|save|add|make|take|set|creating|create)"
    rf"(?: down)? (?P<way>more|less|fewer)(?: or (?:less|fewer|more))?(?: often)?(?: (?P<x>\w+(?: \w+)?))??(?: often)?{_LATELY}$", re.IGNORECASE)
_GROWING = lazy_compile(rf"^(?:is|are) (?:my |the )?(?:notebook|notes|collection)(?: still)? (?P<way>growing|shrinking|slowing(?: down)?){_LATELY}$", re.IGNORECASE)
_CHANGED = lazy_compile(rf"^how (?:has|have|did) my (?:writing|notes|note ?taking|notebook) (?:changed?|evolved?|grown?){_LATELY}$", re.IGNORECASE)

#: Under this share the two stretches are level.
_LEVEL = 0.1
#: Fewer notes than this on a side are said to be few.
_FEW = 3


def _month(row: dict, key: str = "created_at") -> tuple[int, int] | None:
    day = query_run.day_of(row.get(key))
    return (day.year, day.month) if day else None


def _called(month: tuple[int, int]) -> str:
    return f"{date(*month, 1):%B %Y}"


def _between(months: list[tuple[int, int]]) -> str:
    first, last = _called(months[0]), _called(months[-1])
    if first == last:
        return first
    return f"{first.split()[0] if months[0][0] == months[-1][0] else first} to {last}"


def _by_month(rows: list[dict]) -> dict[tuple[int, int], list[dict]]:
    held: dict[tuple[int, int], list[dict]] = {}
    for row in rows:
        if (month := _month(row)) is not None:
            held.setdefault(month, []).append(row)
    return dict(sorted(held.items()))


def _verdict(new: float, old: float, up: bool, either: bool, words: tuple[str, str]) -> str:
    """"Yes." or "No." to the way asked, or which way it goes where either was asked."""
    change = (new - old) / old if old else (1.0 if new else 0.0)
    if abs(change) < _LEVEL:
        return "About the same." if either else "No, about the same."
    if either:
        return f"{words[0] if change > 0 else words[1]}."
    return "Yes." if (change > 0) is up else "No, the opposite."


def _figure(n: float) -> str:
    return f"{n:,.0f}" if n >= 10 or n == int(n) else f"{n:.1f}"


def _per_note(rows: list[dict], noun: str, measure: Callable[[dict], int], unit: str, words: tuple[str, str], *, up: bool, either: bool) -> Told:
    """How much of a thing each note has, the latest months with notes against the ones before."""
    held = _by_month(rows)
    months = list(held)
    mean = lambda some: sum(map(measure, some)) / len(some)  # noqa: E731
    if len(months) < 2:
        only = f", all of {_called(months[0])}, with {_figure(mean(rows))} {unit} each on average" if months else ""
        return Told(f"It is too early to tell: you have {_n(len(rows), 'note') if noun == 'notes' else f'{len(rows)} {noun}'}{only}. A trend needs notes from two months or more.")
    side = min(3, len(months) // 2)
    late, early = months[-side:], months[-2 * side:-side]
    new, old = ([row for month in some for row in held[month]] for some in (late, early))
    lead = _verdict(mean(new), mean(old), up, either, words)
    few = f" That is of {_n(len(new), 'note')} against {len(old)}, so take it loosely." if min(len(new), len(old)) < _FEW else ""
    table = _table(("Month", "Notes", f"Average {unit}"), [(_called(m), len(held[m]), _figure(mean(held[m]))) for m in months[-6:]])
    return Told(f"{lead} Your {noun} average {_figure(mean(new))} {unit} in {_between(late)}, against {_figure(mean(old))} in {_between(early)}.{few}\n\n{table}",
                ["Am I writing more or less each month?", "What are my longest notes?"])


def _full_months(first: tuple[int, int], now: datetime) -> list[tuple[int, int]]:
    """Every whole month from the first thing made up to the month before this one."""
    out, (year, month) = [], first
    while (year, month) < (now.year, now.month):
        out.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _amount(rows: list[dict], kind: query_kinds.Kind, now: datetime, *, up: bool, either: bool) -> Told:
    """How many were made each whole month, the latest against the ones before; this month is said, and not counted."""
    held = _by_month(rows)
    this = len(held.get((now.year, now.month), ()))
    whole = _full_months(next(iter(held)), now) if held else []
    if len(whole) < 2:
        return Told(f"It is too early to tell: you have {_n(len(rows), kind.one, kind.many)}{f', {this} of them this month' if this and this < len(rows) else ''}. A trend needs two whole months.")
    side = min(3, len(whole) // 2)
    late, early = whole[-side:], whole[-2 * side:-side]
    new, old = (sum(len(held.get(m, ())) for m in some) / side for some in (late, early))
    lead = _verdict(new, old, up, either, ("More", "Less" if kind.key == "note" else "Fewer"))
    a = " a month" if side > 1 else ""
    #: "November (1)" against "August to October" would weigh one month by three, so both sides are the same length.
    said = f"You made {_figure(new)} {kind.one if new == 1 else kind.many}{a} in {_between(late)}, against {_figure(old)}{a} in {_between(early)}, and {this} this month so far."
    table = _table(("Month", kind.many.capitalize()), [*((_called(m), len(held.get(m, ()))) for m in whole[-6:]), (f"{_called((now.year, now.month))}, so far", this)])
    return Told(f"{lead} {said}\n\n{table}", ["Are my notes getting longer?"] if kind.key == "note" else [])


def _kind_of(word: str) -> query_kinds.Kind | None:
    word = word.lower().strip()
    return next((k for k in query_kinds.KINDS.values() if word in (k.one, k.many) or word in k.called), None)


def _words(row: dict) -> int:
    return int(row.get("words") or 0)


def _trend(text: str, book: Book, now: datetime) -> Told | None:
    return _longer(text, book) or _changed(text, book, now) or _more(text, book, now)


def _longer(text: str, book: Book) -> Told | None:
    if found := _LENGTH.match(text) or _LENGTH_I.match(text):
        which = _notes_of(found["x"], book)
        if which is None:
            return None
        either, up = " or " in text, bool(re.fullmatch(_UP, found["way"], re.I))
        return _per_note(which[0], which[1], _words, "words", ("Longer", "Shorter"), up=up, either=either)
    return None


def _changed(text: str, book: Book, now: datetime) -> Told | None:
    if _CHANGED.match(text):
        rows = book.rows("note")
        made, long = _amount(rows, query_kinds.KINDS["note"], now, up=True, either=True), _per_note(rows, "notes", _words, "words", ("Longer", "Shorter"), up=True, either=True)
        if made.text.startswith("It is too early"):
            return made
        return Told(f"**How many.** {made.text}\n\n**How long.** {long.text}", ["What are my longest notes?"])
    if found := _GROWING.match(text):
        return _amount(book.rows("note"), query_kinds.KINDS["note"], now, up=found["way"].lower() == "growing", either=False)
    return None


def _more(text: str, book: Book, now: datetime) -> Told | None:
    found = _AMOUNT.match(text)
    if not found:
        return None
    verb, thing, up, either = found["verb"].lower(), (found["x"] or "").strip(), found["way"].lower() == "more", bool(re.search(r"\b(?:more|less|fewer) or\b", text, re.I))
    if verb.startswith(("tag", "link")) and thing.lower() in ("", "notes", "my notes"):
        key = "tags" if verb.startswith("tag") else "links"
        return _per_note(book.rows("note"), "notes", lambda row: len(row.get(key) or ()), key, ("More", "Fewer"), up=up, either=either)
    kind = _kind_of(thing) if thing else query_kinds.KINDS["note"] if verb.startswith(("writ", "not", "captur", "journal")) else None
    if kind is None or "created_at" not in book.fields(kind.key):
        return None
    return _amount(book.rows(kind.key), kind, now, up=up, either=either)


# --- goals beside each other -------------------------------------------------------------------

_GOALS = lazy_compile(r"^(?:how do (?:all )?(?:of )?my goals (?:compare|stack up|measure up)(?: (?:to|with|against) (?:each other|one another))?|(?:compare|rank) (?:all )?(?:of )?my goals(?: by progress)?|how (?:far along|close) (?:are|am i on|am i with) (?:all )?my goals)$", re.IGNORECASE)
_WHICH = r"(?:which|what)(?: one)?(?: of my)? goals?(?: of mine)?"
_AHEAD = lazy_compile(rf"^{_WHICH} (?:(?:is|are|am i) )?(?:the )?(?:furthest|farthest|closest|nearest|most|best)(?: (?:along|ahead|advanced|complete|completed|progressed|to|done|finished|with|on)\b.*)?$", re.IGNORECASE)
_BEHIND = lazy_compile(rf"^{_WHICH} (?:(?:is|are|am i) )?(?:the )?(?:furthest|farthest|most) (?:behind|from\b.*)$|^{_WHICH} (?:is|are) (?:the )?least\b.*$|^{_WHICH} needs? (?:the )?most (?:work|attention|effort)$", re.IGNORECASE)


def _readable(book: Book, key: str, kind: str = "") -> list[dict]:
    """The rows of a kind an answer may name, of one sort of them where it is said ("goal", not a list)."""
    return [row for row in book.rows(key) if not row.get("is_private") and (not kind or row.get("kind", kind) == kind)]


def _share(row: dict) -> float:
    return row["steps_done"] / len(row["steps"]) if row["steps"] else -1.0


def _progress(row: dict) -> str:
    return f"{row['steps_done']} of {len(row['steps'])} steps done ({_share(row):.0%})" if row["steps"] else "no steps yet"


def _goal_table(rows: list[dict]) -> str:
    cells = [(_link(r), _progress(r), f"{r['target_date']:%-d %B %Y}" if r.get("target_date") else "") for r in rows]
    dated = 3 if any(day for *_, day in cells) else 2
    return _table(("Goal", "Progress", "Due")[:dated], [row[:dated] for row in cells])


def _goal_lead(stepped: list[dict], behind: bool) -> str:
    """Which goal is first of those asked for, or the ones level with it."""
    pick, way = (stepped[-1], "furthest behind") if behind else (stepped[0], "furthest along")
    level = [row for row in stepped if _share(row) == _share(pick)]
    if len(level) == 1:
        return f"{_link(pick)} is {way}: {_progress(pick)}."
    return f"{_some(level)} are level, {way}, at {_share(pick):.0%}."


def _goals(text: str, book: Book) -> Told | None:
    behind = bool(_BEHIND.match(text))
    if not (behind or _GOALS.match(text) or _AHEAD.match(text)):
        return None
    every = _readable(book, "goal", kind="goal")
    if not (rows := sorted((row for row in every if not row["done"]), key=lambda row: (-_share(row), str(row["_title"]).lower()))):
        return Told(f"You have no goals open: {_n(len(every), 'goal')} finished." if every else "You have no goals yet.")
    return Told(_beside(rows, behind))


def _beside(rows: list[dict], behind: bool) -> str:
    if len(rows) == 1:
        return f"{_link(rows[0])} is your only open goal: {_progress(rows[0])}."
    stepped = [row for row in rows if row["steps"]]
    if not stepped:
        return f"None of your {len(rows)} open goals has steps, so there is no progress to compare.\n\n" + "\n".join(f"- {_link(r)}" for r in rows)
    return f"{_goal_lead(stepped, behind)}\n\n{_goal_table(list(reversed(rows)) if behind else rows)}"


# --- what is missing, and what is unfinished ---------------------------------------------------

_SPOT = r"(?:notes|entries|notebook|contacts|address book|goals|documents|docs|reminders|bookmarks)"
_MISSING = lazy_compile(rf"^(?:what(?:'s| is| are)?|whats|where) (?:(?:still )?(?:missing|lacking) (?:from|in|on|with) (?:my |the |all my )*(?P<a>{_SPOT})|(?:do )?(?:my |the |all my )+(?P<b>{_SPOT}) (?:are )?(?:still )?(?:missing|lack(?:ing)?)|(?:are )?the (?:gaps|holes) in (?:my |the )?(?P<c>{_SPOT}))$", re.IGNORECASE)
_UNDONE = r"(?:incomplete|unfinished|half[- ](?:done|finished|written)|not (?:finished|complete|done))"
_UNFINISHED = lazy_compile(rf"^(?:what(?:'s| is)?|whats)(?: still| (?:things )?(?:have i|did i|i have|i) (?:left|leave)| (?:have|do) i (?:got|have))? ?(?:still )?{_UNDONE}(?: in (?:my |the )?(?:notebook|notes|app))?$", re.IGNORECASE)
_WHICH_UNFINISHED = lazy_compile(rf"^(?:(?:which|what)(?: of)?|(?:show|list|find)(?: me)?|any)(?: my)? (?P<x>notes|goals)(?: (?:are|did i leave|have i left|i left|i have left|that are))?(?: still)? {_UNDONE}$|^(?:(?:show|list|find)(?: me)? )?(?:my |all my )?{_UNDONE} (?P<y>notes|goals)$", re.IGNORECASE)

#: What a thing of each kind is expected to have: (the field, how its lack is said, the question that lists them all).
_EXPECTED: dict[str, tuple[tuple[str, str, str], ...]] = {
    "note": (("title", "no title", "Which notes have no title?"), ("category", "no category", "Which notes have no category?"), ("tags", "no tag", "Which notes have no tag?")),
    "contact": (("phone", "no phone number", "Which contacts have no phone number?"), ("email", "no email", "Which contacts have no email?"), ("birthday", "no birthday", "Which contacts have no birthday?")),
    "goal": (("steps", "no steps", "Which goals have no steps?"), ("target_date", "no date to finish by", "")),
    "document": (("category", "no category", "Which documents have no category?"), ("tags", "no tag", "Which documents have no tag?")),
    "reminder": (("note", "no note with them", ""),),
    "bookmark": (("tags", "no tag", "Which bookmarks have no tag?"),),
}


def _bare_notes(rows: list[dict]) -> list[dict]:
    """The notes that hold a title and nothing else, newest first."""
    return [r for r in reversed(rows) if not (_words(r) or r.get("boxes") or r.get("files"))]


def _lacks(kind: str, rows: list[dict]) -> list[tuple[int, str, str]]:
    """(how many, the line, the question that lists them) for each thing some of them lack, the most first."""
    out = []
    for key, lack, ask in _EXPECTED[kind]:
        without = [r for r in reversed(rows) if not r.get(key)]
        out.append((without, lack, ask))
    if kind == "note":
        out.append((_bare_notes(rows), "nothing but a title", "Which notes are empty?"))
    lines = [(len(some), f"- **{len(some)} {'has' if len(some) == 1 else 'have'} {lack}**: {_some(some)}", ask) for some, lack, ask in out if some]
    return sorted(lines, key=lambda line: -line[0])


def _missing(text: str, book: Book) -> Told | None:
    found = _MISSING.match(text)
    if not found:
        return None
    said = next(filter(None, found.groups())).lower()
    kind = query_kinds.KINDS["note"] if said == "notebook" else _kind_of(said)
    if kind is None or kind.key not in _EXPECTED:
        return None
    rows = [r for r in _readable(book, kind.key) if not r.get("done")]
    if not rows:
        return Told(f"You have no {kind.many} yet.")
    return _gaps(rows, kind)


def _gaps(rows: list[dict], kind: query_kinds.Kind) -> Told:
    of = f"your {_n(len(rows), kind.one, kind.many)}" if len(rows) > 1 else f"your one {kind.one}"
    if not (lines := _lacks(kind.key, rows)):
        whole = realise.listed([lack.removeprefix("no ") for _, lack, _ in _EXPECTED[kind.key]])
        return Told(f"Nothing that I can see: {of} {'have' if len(rows) > 1 else 'has'} a {whole}.")
    return Told(f"Of {of}, this is what is missing:\n\n" + "\n".join(line for _, line, _ in lines), [ask for _, _, ask in lines if ask][:3])


def _open_notes(book: Book) -> list[str]:
    notes = book.rows("note")
    lines = [f"- {_link(row)}: {_n(len(row['left']), 'task')} left of {len(row['boxes'])}" for row in sorted(notes, key=lambda r: -len(r["left"])) if row["left"]]
    bare = _bare_notes(notes)
    return lines + ([f"- **Nothing but a title**: {_some(bare)}"] if bare else [])


def _open_goals(book: Book) -> list[str]:
    return [f"- {_link(row)}: " + (f"{row['steps_done']} of {_n(len(row['steps']), 'step')} done" if row["steps"] else f"a {row.get('kind') or 'goal'} with no steps yet")
            for row in _readable(book, "goal") if not row["done"]]


def _open_reminders(book: Book, now: datetime) -> list[str]:
    waiting = [r for r in book.rows("reminder") if not r.get("done")]
    late = [r for r in waiting if r.get("due_at") and r["due_at"].replace(tzinfo=None) < now.replace(tzinfo=None)]
    if not waiting:
        return []
    return [f"- **{_n(len(waiting), 'reminder')} open**{f', {len(late)} overdue' if late else ''}: {_some(late + [r for r in waiting if r not in late])}"]


#: An answer names this many and counts the rest.
_SHOWN = 12


def _unfinished(text: str, book: Book, now: datetime) -> Told | None:
    named = _WHICH_UNFINISHED.match(text)
    if not (named or _UNFINISHED.match(text)):
        return None
    if named:
        only = (named["x"] or named["y"]).lower()
        lines, asks, none = _open_goals(book) if only == "goals" else _open_notes(book), [], f"None of your {only} is unfinished, as far as I can see."
    else:
        only, lines = "", [*_open_notes(book), *_open_goals(book), *_open_reminders(book, now)]
        asks, none = ["What is overdue?", "What are my notes missing?"], "Nothing that I can see: no note, goal or reminder of yours is unfinished."
    if not lines:
        return Told(none)
    more = f"\n\nand {len(lines) - _SHOWN} more." if len(lines) > _SHOWN else ""
    return Told(f"Here is what is unfinished{f' in your {only}' if only else ''}:\n\n" + "\n".join(lines[:_SHOWN]) + more, asks)


# --- who is known best -------------------------------------------------------------------------

_DETAIL = r"(?:details?|info(?:rmation)?|facts|contact details|saved)"
_WHO = lazy_compile(
    rf"^(?:who|which (?:contact|person)|what contact)(?: do| have)? i (?:have |got |know |saved? )+(?:the )?(?P<way>best|more|most|least|fewer|fewest|less)(?: {_DETAIL})?(?: (?:for|about|on|of))?(?P<names>(?:[,:]? .+? or .+)?)$"
    rf"|^(?:who|which (?:contact|person)|what contact)(?: of my contacts)? has (?:the )?(?P<way2>more|most|least|fewer|fewest) {_DETAIL}(?P<names2>(?:[,:]? .+? or .+)?)$", re.IGNORECASE)
#: A contact's own details, in the order they are said.
_DETAILS = (("phone", "phone"), ("email", "email"), ("address", "address"), ("birthday", "birthday"), ("link", "link"), ("description", "a line about them"))


def _details(row: dict) -> list[str]:
    return [said for key, said in _DETAILS if row.get(key)] + sorted(key[4:] for key, value in row.items() if key.startswith("own:") and value)


def _details_said(row: dict) -> str:
    held = _details(row)
    return f"{_n(len(held), 'detail')} ({', '.join(held)})" if held else "no details"


def _best_lead(rows: list[dict], named: bool, way: str) -> str:
    if len(rows) == 1:
        return f"{_link(rows[0])} is {'the only one of them in your contacts' if named else 'your only contact'}: {_details_said(rows[0])}."
    top = [r for r in rows if len(_details(r)) == len(_details(rows[0]))]
    if len(top) == 1:
        return f"{_link(rows[0])}, with the {way}: {_details_said(rows[0])}."
    return f"{_some(top)} are level with the {way}: {_n(len(_details(top[0])), 'detail')} each."


def _known_best(text: str, book: Book) -> Told | None:
    found = _WHO.match(text)
    if not found:
        return None
    few = (found["way"] or found["way2"]).lower() in ("least", "fewer", "fewest", "less")
    return _by_details(book, set(re.findall(r"[\w'-]+", (found["names"] or found["names2"] or "").lower())) - {"or", "and", "the", "my"}, few)


def _by_details(book: Book, names: set[str], few: bool) -> Told:
    every = book.rows("contact")
    if not every:
        return Told("You have no contacts yet.")
    rows = [r for r in every if not names or names & set(str(r["_title"]).lower().split())]
    if not rows:
        return Told(f"None of your contacts is called {realise.listed([n.capitalize() for n in sorted(names)], 'or')}.")
    rows.sort(key=lambda r: (len(_details(r)) * (1 if few else -1), str(r["_title"]).lower()))
    lead = _best_lead(rows, bool(names), "fewest" if few else "most")
    listed = "\n\n" + "\n".join(f"- {_link(r)}: {_details_said(r)}" for r in rows[:6]) if len(rows) > 1 else ""
    return Told(lead + listed, ["What is missing from my contacts?"])


# --- titles by length, and picks at random -----------------------------------------------------

_TITLES = lazy_compile(
    r"^(?:(?:which|what)(?: of my)? (?P<k1>notes?|documents?|docs?|boards?|goals?) (?:has|have|had|with) (?:the )?(?P<w1>longest|shortest) (?:titles?|names?)"
    r"|(?:(?:what(?:'s| is| are)|whats|show(?: me)?|find|give me) )?(?:my |the )?(?P<w2>longest|shortest) (?:(?P<k2>note|document|doc|board|goal) )?titles?(?: (?:of|in|on|among) (?:my |all my |the )?(?P<k3>notes|documents|docs|boards|goals|notebook))?)$", re.IGNORECASE)
_COUNTS = {"a": 1, "an": 1, "one": 1, "any": 1, "two": 2, "a couple of": 2, "a couple": 2, "three": 3, "some": 3, "a few": 3, "few": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_HOW_MANY = rf"(?P<n>\d{{1,3}}|{'|'.join(sorted(_COUNTS, key=len, reverse=True))})"
_THINGS = r"(?P<x>(?:[\w'-]+ ){0,3}?(?P<kind>notes?|entries|entry|documents?|docs?|boards?|bookmarks?|contacts?|reminders?|goals?|files?|images?|pictures?|photos?)(?: .+)?)"
_LEAD = r"(?:(?:please|can you|could you|show|give|pick|find|get|choose|fetch|read|list|me|out|i want|let me see) )*"
_RANDOM = lazy_compile(rf"^{_LEAD}{_HOW_MANY} random {_THINGS}$", re.IGNORECASE)
_AT_RANDOM = lazy_compile(rf"^{_LEAD}{_HOW_MANY} (?:of my )?{_THINGS} (?:at random|randomly)$", re.IGNORECASE)
#: No more than this many are picked at once; the answer says so.
_MOST_PICKED = 20


def _title_size(row: dict) -> int:
    return len(str(row["title"]).strip())


def _titles(text: str, book: Book) -> Told | None:
    found = _TITLES.match(text)
    if not found:
        return None
    kind = _kind_of(found["k1"] or found["k2"] or found["k3"] or "notes") or query_kinds.KINDS["note"]
    rows = [r for r in _readable(book, kind.key) if str(r.get("title") or "").strip()]
    if not rows:
        return Told(f"None of your {kind.many} has a title yet." if book.rows(kind.key) else f"You have no {kind.many} yet.")
    return _by_title_size(rows, kind, (found["w1"] or found["w2"]).lower())


def _by_title_size(rows: list[dict], kind: query_kinds.Kind, way: str) -> Told:
    rows.sort(key=_title_size, reverse=way == "longest")
    size = _n(_title_size(rows[0]), "character")
    top = [r for r in rows if _title_size(r) == _title_size(rows[0])]
    lead = f"{_link(rows[0])} has the {way} title of your {_n(len(rows), 'titled ' + kind.one, 'titled ' + kind.many)}: {size}." if len(top) == 1 else f"{_some(top)} have the {way} titles: {size} each."
    rest = rows[len(top):len(top) + 4]
    return Told(lead + ("\n\nThen:\n\n" + "\n".join(f"- {_link(r)}, {_title_size(r)}" for r in rest) if rest else ""))


def _picked_from(phrase: str, kind: str, book: Book) -> Plan | None:
    """Which things to pick from: "random notes about travel" is read as "notes about travel"."""
    many = phrase.replace(kind, re.sub(r"y$", "ie", kind.rstrip("s")) + "s", 1)
    plan = query_answer.understood(many, book)
    return plan if isinstance(plan, Plan) and not (plan.agg or plan.group or plan.sides) else None


def _pick_lead(n: int, wanted: int, of: int, one: str, many: str) -> str:
    if n < of:
        capped = f" (I pick {_MOST_PICKED} at most)" if wanted > _MOST_PICKED else ""
        return f"Here {'is' if n == 1 else 'are'} {n} of your {of:,} {many}, picked at random{capped}:"
    if n == 1:
        return f"You have {'only ' if wanted > 1 else 'just '}1 {one}, so it is the pick:"
    return f"You have {'only ' if n < wanted else 'just '}{n} {many}, so here are all of them, in a random order:"


def _picked(text: str, book: Book) -> Told | None:
    found = _RANDOM.match(text) or _AT_RANDOM.match(text)
    if not found:
        return None
    wanted = int(found["n"]) if found["n"].isdigit() else _COUNTS[found["n"].lower()]
    if wanted == 0 or wanted == 1 and re.fullmatch(r"\w+", found["x"]):
        return None  # "a random note" is `composer_kinds.picked`'s, over every kind of thing
    plan = _picked_from(found["x"], found["kind"], book)
    if plan is None:
        return None
    rows, kind = [r for r in query_run.run(plan, book).rows if not r.get("is_private")], query_kinds.KINDS[plan.kind]
    one, many = (query_kinds.noun_of(plan.conds, noun) for noun in (kind.one, kind.many))
    if not rows:
        return Told(f"You have no {one}, so there is nothing to pick from.")
    pick = random.sample(rows, min(wanted, len(rows), _MOST_PICKED))  # noqa: S311  # a pick to read, no secret
    again = [f"{wanted} more random {kind.many}"] if len(rows) > len(pick) > 1 and not plan.conds else []
    return Told(_pick_lead(len(pick), wanted, len(rows), one, many) + "\n\n" + "\n".join(f"- {_link(r)}" for r in pick), again)


# --- the one way in ----------------------------------------------------------------------------

_OPENING = lazy_compile(r"^(?:(?:hey|hi|ok|okay|so|and|but|well|please|tell me|do you know|can you tell me|i wonder|just)[ ,]+)+", re.IGNORECASE)


_ASKED = (_LENGTH, _LENGTH_I, _AMOUNT, _GROWING, _CHANGED, _GOALS, _AHEAD, _BEHIND, _MISSING, _UNFINISHED, _WHICH_UNFINISHED, _WHO, _TITLES, _RANDOM, _AT_RANDOM)


def _bare(question: str) -> str:
    """The question without its opening, its please and its full stop."""
    text = " ".join(str(question or "").replace("’", "'").split()).strip(" .!?")
    text = re.sub(r"[ ,]+(?:please|pls|thanks)$", "", _OPENING.sub("", text), flags=re.I)
    return re.sub(r"\b(\w+) more random\b", r"\1 random", text, flags=re.I) if len(text) <= 160 else ""


def asks(question: str) -> bool:
    """Whether the words are one of these, whatever the notebook holds: they are of the notes, not of how the app works
    (`question_source`), though the Guide has the same words as its examples."""
    text = _bare(question)
    return bool(text) and (any(pattern.match(text) for pattern in _ASKED) or query_trends_more.asks(text))


def _of_a_subject(text: str, book: Book, now: datetime) -> Told | None:
    """How much is written of one subject, month by month; what a count cannot say ("better") is said."""
    asked = query_trends_more.of_a_subject(text)
    if asked is None or _kind_of(asked[0]) or asked[0].lower() in ("writing", "note taking", "notebook"):
        return None
    subject, way = asked
    rows = query_trends_more.titled(subject, book.rows("note"))
    if not rows and way != "better":
        named = _notes_of(f"my {subject} notes", book)
        rows = named[0] if named and len(named[0]) > 1 else []
    if not rows:
        return None
    made = _amount(rows, query_kinds.KINDS["note"], now, up=way != "less", either=way in ("", "better"))
    lead = f"I can count your notes about {subject}, not judge how it is going. " if way == "better" else f"Your notes about {subject}: "
    latest = f"\n\nThe latest: {_some(list(reversed(rows)), 3)}."
    return Told(lead + (made.text if way == "better" else made.text[0].lower() + made.text[1:]) + latest, [f"What do my notes say about {subject}?"])


def said(question: str, session: Session, now: datetime) -> Told | None:
    """The answer, or None when the question is none of these."""
    text = _bare(question)
    if not text:
        return None
    book = query_kinds.book(session, now)
    for got in (query_trends_more.keeping(text, book, now, _link), query_trends_more.forgotten(text, book, now, _link), query_trends_more.mentioned(text, book)):
        if got is not None:
            return Told(*got)
    return _of_a_subject(text, book, now) or _trend(text, book, now) or _goals(text, book) or _missing(text, book) or _unfinished(text, book, now) or _known_best(text, book) or _titles(text, book) or _picked(text, book)
