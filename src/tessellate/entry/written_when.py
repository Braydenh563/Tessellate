"""When each part of a document was written: every line of the text as it stands, with the day it was first written and
the day its words were last changed, read back from the versions the document already keeps (`DocumentRevision`).

No model and nothing stored. A line that has not changed keeps its day however far it moved, a line cut and pasted back
is still as old as it was, and one that was reworded is the old line's, changed. What the versions cannot say is said
so: they start somewhere, and before that there is only "by" a day."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime

from tessellate.core import task_line

#: Of the fewer words of the two, how many must be shared for a line to be the older one reworded.
SAME = 0.5
#: Lines one save can both take out and put in before pairing them is skipped: past it the text was replaced, not edited.
PAIRS_MOST = 160
_WORD = re.compile(r"\w+", re.UNICODE)
_MARK = re.compile(r"^(?:[-*+]|\d+[.)]|#{1,6}|>)\s+")


@dataclass(frozen=True)
class Origin:
    first: datetime
    last: datetime
    by: str = "edit"  # who made the last change: a revision's `source`
    before: bool = False  # `first` is only "by then": the versions do not reach back further


@dataclass(frozen=True)
class Part:
    line: int
    to: int
    origin: Origin


def _key(line: str) -> str:
    """The words of a line: its indent, its list mark and a box ticked since are not a rewording."""
    text = line.strip()
    boxed = task_line.LEAD.match(text)
    return " ".join((text[boxed.end() :] if boxed else _MARK.sub("", text)).split())


def _reworded(new: dict[str, None], gone: list[str]) -> dict[str, str]:
    """Which of the lines gone each new one was, by the words they share, each used once, the likest first."""
    if len(new) > PAIRS_MOST or len(gone) > PAIRS_MOST:
        return {}
    old = {key: set(_WORD.findall(key.casefold())) for key in gone}
    likely = []
    for key in new:
        words = set(_WORD.findall(key.casefold()))
        for other, theirs in old.items():
            least = min(len(words), len(theirs))
            if least > 1 and len(words & theirs) >= least * SAME:
                likely.append((len(words & theirs) / max(len(words), len(theirs)), key, other))
    pairs: dict[str, str] = {}
    used: set[str] = set()
    for _, key, other in sorted(likely, key=lambda t: -t[0]):
        if key not in pairs and other not in used:
            pairs[key] = other
            used.add(other)
    return pairs


def _origins(texts: list[tuple[str, datetime, str]], made: datetime, before: bool) -> tuple[dict[str, Origin], Callable[[str], str]]:
    """Where each line of any of the texts came from, by its key, and the reader of keys."""
    known: dict[str, Origin] = {}
    read: dict[str, str] = {}  # a line's key: one version is mostly the lines of the one before

    def key_of(line: str) -> str:
        if (key := read.get(line)) is None:
            key = read[line] = _key(line)
        return key

    standing: dict[str, None] = {}
    when, by = made, "edit"
    for text, replaced, source in texts:
        lines = dict.fromkeys(key for line in text.splitlines() if (key := key_of(line)))
        fresh = dict.fromkeys(key for key in lines if key not in known)
        was = _reworded(fresh, [key for key in standing if key not in lines]) if fresh else {}
        for key in fresh:
            older = known.get(was.get(key, ""))
            known[key] = replace(older, last=when, by=by) if older else Origin(when, when, by, before)
        standing, when, by, before = lines, replaced, source or "edit", False
    return known, key_of


def parts(versions: Iterable[tuple[str, datetime, str]], now: str, made: datetime, *, whole: bool = True) -> list[Part]:
    """Runs of the lines of `now` with one origin. `versions`: (the text, the day it was replaced, by whom), oldest first;
    `made`: when the first text was written, `whole` False when older versions were let go, so `made` is only "by then"."""
    known, key_of = _origins([*versions, (now, made, "")], made, not whole)
    found: list[Part] = []
    for at, line in enumerate(now.splitlines()):
        origin = known.get(key_of(line))
        if origin and found and found[-1].origin == origin:
            found[-1] = replace(found[-1], to=at)
        elif origin:
            found.append(Part(at, at, origin))
    return found
