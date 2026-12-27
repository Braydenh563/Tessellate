"""How a note is quoted when it is asked when a thing happened: its own words, its own day, how long ago that was written.

`ai/told_when.py` picks the notes and this says them."""

from __future__ import annotations

import re
from collections.abc import Iterator
from collections.abc import Callable
from datetime import date
from itertools import pairwise
from typing import NamedTuple

from tessellate.ai import realise
from tessellate.core import task_line
from tessellate.core.calendar_words import MONTHS, WEEKDAYS, day_said
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_GAP
from tessellate.entry import manager_text

_ITEM = lazy_compile(rf"^\s*(?:>\s*)?(?:#{{1,6}}\s+|[-*+]\s+|\d{{1,3}}[.)]\s+)?(?:\[(?P<box>{task_line.EITHER})\]\s+)?")
ON_THE_DAY = lazy_compile(r"\b(?:today|tonight|yesterday|this (?:morning|afternoon|evening)|last night|finally)\b", re.I)
#: Marks that are drawn, not read ("my_file" and "2 * 3" keep theirs), and a web link, which is its words.
_MARKS = lazy_compile(r"\*\*|~~|`+|(?<![\w*_])[*_]{1,2}(?=\w)|(?<=\w)[*_]{1,2}(?![\w*_])")
_WEB = lazy_compile(r"!?\[([^\[\]]{1,300})\]\([^()\s]{1,1000}\)")
#: The hashtags a line ends with are filing, not words.
_TAGS = lazy_compile(r"(?<=\S)(?:[ ]#[\w/-]{1,60})+$")
_FENCE = ("```", "~~~", "---")
_STOPS = (".", "!", "?", "…", ",")
_AT_MOST = 160
SHOWN = 3
#: How surely a sentence tells of it: as done; as planned, asked or not done; somebody else's or part of it; only its name.
TELLS, HALF, NEAR, NAMED = 3, 2, 1, 0


class Told(NamedTuple):
    """One note's words on it. `turn`: 2 tells of its end, 1 puts it right."""

    day: date
    note: dict
    words: str
    level: int
    turn: int
    title: str
    on_the_day: bool


def sentences(content: str) -> Iterator[tuple[int, bool, str, str]]:
    """A note's sentences, marks off, each with its line, whether that is a heading or the note's name, and its to-do box."""
    said = [line for line in content[:40_000].splitlines() if line.strip()]
    for at, line in enumerate(said):
        mark = _ITEM.match(line)
        body = line[mark.end():].strip()
        if body and not body.startswith(_FENCE):
            plain = _TAGS.sub("", _MARKS.sub("", _WEB.sub(r"\1", manager_text.wiki_plain(body)))).replace("[", "(").replace("]", ")").strip("|` ")
            heading = line.lstrip().startswith("#") or not at and len(said) > 1 and len(plain) < 60 and plain[-1:] not in _STOPS and not mark["box"]
            yield from ((at, heading, s, mark["box"] or "") for s in SENTENCE_GAP.split(plain) if s.strip())


def _around(lines: list[tuple[int, bool, str, str]], at: int) -> str:
    """The sentence with what stands beside it, what follows first: "We moved house today. We wish." is no move. A to-do
    stands alone, with its box."""
    if box := lines[at][3]:
        return f"{'☐' if box == ' ' else '☑'} {lines[at][2]}"
    first, last = at, at
    size = len(lines[at][2])
    for step in (1, 1, -1):
        beside = last + 1 if step > 0 else first - 1
        if 0 <= beside < len(lines) and not lines[beside][1] and not lines[beside][3] and size + len(lines[beside][2]) < _AT_MOST:
            size += len(lines[beside][2])
            first, last = min(first, beside), max(last, beside)
    said = lines[first][2]
    for (line, _, before, _), (now, _, words, _) in pairwise(lines[first:last + 1]):
        said += (" / " if now != line and before[-1:].isalnum() else " ") + words
    return said


def as_told(note: dict, lines: list[tuple[int, bool, str, str]], at: int, level: int, turn: int = 0) -> Told:
    day = note["created_at"].date()
    title = lines[0][2].rstrip(":") if lines[0][1] and at and not lines[0][2].startswith(day_said(day, day)) else ""
    words = realise.cut_title(_around(lines, at), 2 * _AT_MOST).replace("“", "‘").replace("”", "’")
    return Told(day, note, words, level, turn, realise.cut_title(title, 60), ON_THE_DAY.search(lines[at][2]) is not None)


def _since(day: date, today: date, unit: str = "") -> str:
    """"206 days ago, about seven months": the count is the note's, never the event's."""
    gap = max((today - day).days, 0)
    months = round(gap / 30.44)
    if unit == "weeks" and gap >= 14:
        about = realise.counted(gap // 7, "week")
    elif months < 12 or unit == "months":
        about = realise.counted(months, "month")
    else:
        about = realise.counted(round(gap / 365.25), "year")
    return ("today", "yesterday")[gap] if gap < 2 else f"{gap:,} days ago" + (f", about {about}" if months > 1 else "")


def _quoted(words: str) -> str:
    return f"“{words}”" if words[-1:] in _STOPS[:4] else f"“{words}”."


def _named(it: Told, today: date) -> str:
    """The note as its link names it: its name, where it has one ("Novel"), its day, and a later change."""
    name, changed = f" “{it.title}”" if it.title else "", it.note.get("edited_at")
    changed = f", changed on {day_said(changed.date(), today)}," if changed and changed.date() > it.day else ""
    return f"ote{name} of {day_said(it.day, today)}](#/notes/{it.note['id']}){changed}"


def _wrote(it: Told, today: date, unit: str = "") -> str:
    return f"{_quoted(it.words)} {'You added that note' if it.note.get('brought') else 'You wrote that'} {_since(it.day, today, unit)}."


def _row(it: Told, today: date, unit: str = "") -> str:
    return f"- [N{_named(it, today).rstrip(',')}, {'added' if it.note.get('brought') else 'written'} {_since(it.day, today, unit)}: {_quoted(it.words)}"


def chosen(found: list[Told], last: bool) -> tuple[list[Told], list[Told]]:
    """At most three: those that tell of it, its end and what puts it right, and beside them those that only plan it, deny
    it or name it. "When did I last" takes the newest that tells it as done and what a later note says."""
    top = max(t.level for t in found)
    whole = [t for t in found if t.level == top]
    lead = whole[-1] if last else next((t for t in whole if t.on_the_day), whole[0])
    rest = _beside(found, lead, last and top == TELLS)
    shown = [lead, *sorted(rest, key=lambda t: (_tells(t, lead), t.turn == 2, t.level, t.day))[1 - SHOWN:]]
    kept = [t for t in found if t in shown]
    return [t for t in kept if _tells(t, lead)], [t for t in kept if not _tells(t, lead)]


def _tells(it: Told, lead: Told) -> bool:
    return it.level == lead.level or bool(it.turn) and it.day >= lead.day


def _beside(found: list[Told], lead: Told, since: bool) -> list[Told]:
    """The rest. What came before the last time is counted, not shown; of what only names the thing, all is shown or none."""
    rest = [t for t in found if t is not lead and not (since and t.day < lead.day)]
    return rest if len(rest) < SHOWN else [t for t in rest if t.level > NAMED or t.turn and t.day >= lead.day]


def say(story: list[Told], beside: list[Told], more: int, today: date, *, says: bool = True, first: bool = False, unit: str = "",
        doubted: Callable[[str], object] | None = None) -> tuple[str, list[dict]]:
    """The notes that tell of it, those beside them and how many more there are, with the rows it cites. `doubted`:
    for "the last time", a note that only plans it ("Might see Ola") is not the one led with."""
    cited = [{"note_id": t.note["id"], "sentence": t.words, "tells": t.level == TELLS} for t in (*story, *beside)]
    if not says:
        pool = (*story, *beside) if doubted else story
        lead = max(pool, key=lambda t: (not (doubted and doubted(t.words)), t.on_the_day, t.day)) if not first else story[0]
        beside = [t for t in (*story, *beside) if t is not lead]
        which = "earliest that comes near" if first and beside else "nearest"
        said = f"The {which} is your [n{_named(lead, today).rstrip(',')}: {_wrote(lead, today, unit)}"
    elif len(story) == 1:
        said = f"[Your n{_named(story[0], today)} says {_wrote(story[0], today, unit)}"
    else:
        said = "Your notes say, oldest first:\n\n" + "\n".join(_row(t, today, unit) for t in story)
    if beside:
        said += "\n\nAlso in your notes:\n\n" + "\n".join(_row(t, today, unit) for t in beside)
    return said + (f"\n\n{realise.counted(more, 'more note').capitalize()} {'mentions' if more == 1 else 'mention'} it." if more else ""), cited


def of_another(it: Told, today: date) -> tuple[str, list[dict]]:
    """Every note that has it says it of somebody else: theirs is shown, and no day is called mine."""
    said = f"{_SAYS_NOT} when that was for you. The nearest is somebody else's, in your [n{_named(it, today).rstrip(',')}: {_quoted(it.words)}"
    return said, [{"note_id": it.note["id"], "sentence": it.words}]


def not_done(it: Told, today: date) -> tuple[str, list[dict]]:
    """Every note that has it only plans, fears or denies it: it is shown, and no day is called the doing's."""
    said = f"{_SAYS_NOT} that this has happened. The nearest is your [n{_named(it, today).rstrip(',')}: {_quoted(it.words)}"
    return said, [{"note_id": it.note["id"], "sentence": it.words}]


def still_open(it: Told, today: date) -> tuple[str, list[dict]]:
    """Only a to-do that is not ticked names it: no day of it is the doing's."""
    said = f"Your notes do not say when that was. It is still open in your [n{_named(it, today).rstrip(',')}: {_quoted(it.words)}"
    return said, [{"note_id": it.note["id"], "sentence": it.words}]


_DAY_SAID = lazy_compile(rf"\b(?:{'|'.join((*WEEKDAYS, *MONTHS))}|\d{{4}}|today|yesterday|tonight|ago|days?|weeks?|months?|years?)\b", re.I)
_TO_COME = lazy_compile(r", in (?:about )?\w+ (?:days?|weeks?|months?|years?)\b", re.I)


#: A reader's own "not in your notes", which quotes the nearest one: a "today" there is the note's, and dates nothing.
_SAYS_NOT = "Your notes do not say"


def dated(said: str) -> bool:
    """Whether an older reader's answer says when: a day of its own, none still to come."""
    return not said.startswith(_SAYS_NOT) and _TO_COME.search(said) is None and _DAY_SAID.search(said) is not None


def leaves_open(said: str, cited: set[int], telling: set[int]) -> bool:
    """Whether an older reader's answer leaves out when it was: it gives a day still to come, states none, or stands on
    other notes than the ones that tell it as done."""
    return bool(_TO_COME.search(said)) or bool(telling) and (not dated(said) or not cited & telling)
