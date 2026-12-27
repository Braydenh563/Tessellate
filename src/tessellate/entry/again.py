"""A note written again and again ("Kiln log 5", "Weekly review 12 March", "Knee again"): the notes that carry one name
once its number and its date are taken off, how often they come, and what the next one is called.

No model and nothing stored: read from the titles each time (`repo/visible_notes.named_with`), so a rename, the bin or
the private vault changes it at once. Precision first: three notes at least, the whole name the same, and a rhythm is
only said when the gaps between them are alike."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from statistics import median, quantiles

from tessellate.core.calendar_words import DAY_NUMBER
from tessellate.entry.manager_text import UNTITLED, display_title

LEAST = 3
#: A name past this many words is a sentence, not a name.
WORDS_MOST = 8
#: The notes sent with one: the strip draws a mark for each, and past this only the nearest.
SHOWN = 240

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DAY = r"(?:mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:rs|rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
_YEAR = r"(?:,?\s+(?:19|20)\d\d)?"
#: A date, however it is written, with a weekday before it. A month or a weekday alone is a word ("May", "Sunday run").
_DATE = re.compile(
    rf"\b(?:{_DAY},?\s+)?(?:\d{{4}}-\d\d(?:-\d\d)?|\d{{1,2}}[/.]\d{{1,2}}[/.]\d{{2,4}}|{DAY_NUMBER}\s+{_MONTH}\b{_YEAR}|{_MONTH}\s+(?:{DAY_NUMBER}|(?:19|20)\d\d)\b{_YEAR})(?!\w)",
    re.IGNORECASE,
)
_LAST_DAY = re.compile(rf"(?<=\w)[\s,]+{_DAY}$", re.IGNORECASE)
_UNITS = "km|mi|miles?|kg|g|lbs?|ml|l|cm|mm|m|min|mins|minutes|hrs?|hours?|h|am|pm|%"
#: A number with its mark ("#5", "no. 5", "v2", "£95") and the unit after it.
_NUMBER = re.compile(rf"(?:\bno\.?\s*|[#£$€]|\bv(?=\d))?\b\d(?:[\d.,:]*\d)?(?:st|nd|rd|th)?(?:\s?(?:{_UNITS})(?!\w))?", re.IGNORECASE)
#: What follows the number after a colon or a dash is that one's own title ("Chapter 3: The harbour").
_TAIL = re.compile(r"(?:\s*[:\u2013\u2014]|\s+-)\s+.*$")
_WORD = re.compile(r"[^\W\d_][^\W_]*(?:['’][^\W_]+)?")
_ISO = re.compile(r"\b\d{4}-\d\d-\d\d\b")


@dataclass(frozen=True)
class Again:
    label: str
    rows: list[tuple[int, str, datetime]]  # (id, title, written), oldest first


def name_of(title: str) -> str:
    """The title less its number and its date: "Kiln log 5: a crack" is "Kiln log". "" when no name is left."""
    if title == UNTITLED:
        return ""
    bare = _DATE.sub("\0", title)
    marked = _NUMBER.sub("\0", bare)
    cut = _TAIL.search(marked)
    if cut and "\0" in marked[: cut.start()]:
        marked = marked[: cut.start()]
    label = re.sub(r"\(\s*\)", " ", marked.replace("\0", " "))
    label = re.sub(r"\s+", " ", label).strip(" ,:;.-\u2013\u2014#/")
    label = _LAST_DAY.sub("", label).strip(" ,:;.-\u2013\u2014")
    words = _WORD.findall(label)
    return label if 0 < len(words) <= WORDS_MOST and any(len(w) > 2 or not w.isascii() for w in words) else ""


def key_of(label: str) -> tuple[str, ...]:
    return tuple(w.casefold().replace("’", "'") for w in _WORD.findall(label))


def word_to_find(label: str) -> str:
    """The word every note of this name holds, for the read that narrows to them: the longest plain one, since SQLite
    folds the case of ASCII only. "" when there is none."""
    return max((w for w in _WORD.findall(label) if w.isascii()), key=len, default="")


def gather(content: str, rows: Iterable[tuple[int, str, datetime]], least: int = LEAST) -> Again | None:
    """The notes among `rows` (id, the start of its text, written) called what `content` is called, oldest first."""
    label = name_of(display_title(content))
    if not label:
        return None
    key = key_of(label)
    found = [(i, title, when) for i, text, when in rows if key_of(name_of(title := display_title(text))) == key]
    return Again(label, sorted(found, key=lambda r: (r[2], r[0]))) if len(found) >= least else None


#: A clause holds one reading when it holds one number: "water 350g", "350g water", "bake: 45 min".
_CLAUSE = re.compile(r"[;\n]|[,.](?!\d)")
_VALUE = re.compile(rf"(?<![\w.,])\d+(?:[.,:]\d+)*(?:\s?(?:{_UNITS}|°[CF]?)(?![\w]))?", re.IGNORECASE)
_EDGE = re.compile(r"^(?:and|with|then|plus|of|at|for|in|to|the|a)\b|\b(?:of|at|for|to|is|was)$", re.IGNORECASE)
#: The changes said in one line; more would be the whole note again.
CHANGES_MOST = 4


def _readings(content: str) -> dict[str, tuple[str, str]]:
    """{label folded: (label, value)} of the body's clauses with exactly one number and a short name beside it."""
    found: dict[str, tuple[str, str]] = {}
    body = content.split("\n", 1)[1] if "\n" in content else ""
    for clause in _CLAUSE.split(body):
        values = list(_VALUE.finditer(clause))
        if len(values) != 1:
            continue
        label = f"{clause[: values[0].start()]} {clause[values[0].end():]}".strip(" \t-*:=()#>[]")
        label = _EDGE.sub("", label.strip()).strip(" :=")
        if 0 < len(label.split()) <= 3 and _WORD.search(label):
            found.setdefault(label.casefold(), (label, values[0][0]))
    return found


def since(old: str, new: str) -> list[str]:
    """What the readings say changed from `old` to `new`: "water 350g to 375g", then what `new` adds. No model."""
    before, after = _readings(old), _readings(new)
    changed = [f"{label} {before[key][1]} to {value}" for key, (label, value) in after.items() if key in before and before[key][1] != value]
    #: Only a shared reading says the two are comparable.
    if not before.keys() & after.keys():
        return []
    added = [f"new: {label} {value}" for key, (label, value) in after.items() if key not in before]
    return (changed + added)[:CHANGES_MOST] if changed or added else []


def previous(rows: list[tuple[int, str, datetime]], at: int) -> int | None:
    """The row before `rows[at]` in the series: the next number down where every title carries one, else the one written before."""
    numbers = [re.findall(r"\d+", _DATE.sub("", title).split(":")[0]) for _, title, _ in rows]
    if all(len(n) == 1 for n in numbers):
        lower = [(int(n[0]), i) for i, n in enumerate(numbers) if int(n[0]) < int(numbers[at][0])]
        return max(lower)[1] if lower else None
    return at - 1 if at else None


def rhythm(days: list[date]) -> str:
    """"about every 3 weeks", or "" when the gaps are too unlike one another to say one."""
    every = sorted(set(days))
    gaps = [(b - a).days for a, b in zip(every, every[1:])]
    if len(gaps) < 2:
        return ""
    low, middle, high = quantiles(gaps, n=4, method="inclusive") if len(gaps) > 2 else (min(gaps), median(gaps), max(gaps))
    if high > 3 * low:
        return ""
    if middle < 1.5:
        return "most days"
    if middle < 5.5:
        return "every few days"
    for size, word, until in ((7, "week", 26), (30.44, "month", 320), (365.25, "year", 10_000)):
        if middle < until:
            n = max(1, round(middle / size))
            return f"about every {word}" if n == 1 else f"about every {n} {word}s"
    return ""


def next_title(again: Again, today: date) -> str:
    """What the next one is called: the number after the latest where they are numbered in turn, today where each
    carries its ISO date, else the bare name."""
    latest = again.rows[-1][1]
    titles = [title for _, title, _ in again.rows]
    if _ISO.search(latest):
        return _TAIL.sub("", _ISO.sub(today.isoformat(), latest, count=1))
    if any(_DATE.search(t) for t in titles):
        return again.label
    numbers = [re.findall(r"\d+", t.split(":")[0]) for t in titles]
    if all(len(n) == 1 for n in numbers):
        count = [int(n[0]) for n in numbers]
        steps = [b - a for a, b in zip(count, count[1:])]
        if sum(1 for s in steps if s == 1) * 3 >= len(steps) * 2:
            top = max(count)
            source = titles[count.index(top)]
            cut = _TAIL.sub("", source)
            source = cut if re.search(r"\d", cut) else source
            return re.sub(r"\d+", lambda m: str(top + 1).zfill(len(m[0])), source, count=1)
    return again.label


def headings(content: str) -> str:
    """The latest one's own headings under its title, for the next to start from; one with a date in it was that day's."""
    fence, found = False, []
    for line in content.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        elif not fence and re.match(r"#{2,6}\s+\S", line) and not _DATE.search(line):
            found.append(line.rstrip())
    return "\n\n".join(found)
