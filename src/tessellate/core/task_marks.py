"""The dates other apps write on a task's line, read where a task is read (L-general-12101).

A vault keeps a task's due day in the line itself: `📅 2027-01-04` (Obsidian's Tasks), `[due:: 2027-01-04]` (Dataview),
`@{2027-01-04}` (Kanban), `(@2027-01-04 09:00)` (Reminder). The words stay in the note as written, so the vault still
reads it; here they are marks like `!high`: not said in the task's name, and kept when it is changed.
"""

from __future__ import annotations

import re

_DAY = r"\d{4}-\d\d-\d\d"
_TIME = r"(?:[ T]\d\d:\d\d)?"
_SIGNS = "📅🗓⏳⌛🛫➕✅❌"
_LEVELS = {"🔺": "high", "⏫": "high", "🔼": "high", "🔽": "low", "⏬": "low"}
_LEVEL = re.compile(rf"[ \t]*([{''.join(_LEVELS)}])\ufe0f?")
_REPEAT = rf"🔁\ufe0f?[ \t]*(every[^\n\[(@{_SIGNS}{''.join(_LEVELS)}]{{0,60}})"
_FIELDS = "due|scheduled|start|created|completion|cancelled|repeat"
#: Any of them, with the space before it.
MARK = re.compile(
    rf"(?:^|(?<=\s))(?:[{_SIGNS}]\ufe0f?[ \t]*{_DAY}|{_REPEAT}|[\[(](?:{_FIELDS})::[^\])\n]{{0,60}}[\])]"
    rf"|\(@{_DAY}{_TIME}\)|@\{{{_DAY}\}}(?:[ \t]*@@\{{\d\d:\d\d\}})?|@{_DAY}{_TIME}(?=\s|$))[ \t]*"
)
#: The day it is due, the surest first: a day it is planned for stands in where no due day is written.
_DUE = tuple(re.compile(pattern) for pattern in (
    rf"[📅🗓]\ufe0f?[ \t]*({_DAY})()", rf"[\[(]due::[ \t]*({_DAY})(?:[ T](\d\d:\d\d))?",
    rf"\(?@({_DAY})(?:[ T](\d\d:\d\d))?", rf"@\{{({_DAY})\}}(?:[ \t]*@@\{{(\d\d:\d\d)\}})?",
    rf"[⏳⌛]\ufe0f?[ \t]*({_DAY})()", rf"[\[(]scheduled::[ \t]*({_DAY})()",
))
_EVERY = re.compile(rf"{_REPEAT}|[\[(]repeat::[ \t]*(every[^\])\n]{{0,60}})[\])]")


def without(words: str) -> str:
    """The words with none of these marks."""
    return _LEVEL.sub("", MARK.sub("", words))


def level(words: str) -> str | None:
    """high or low, where the line carries another app's priority sign."""
    found = _LEVEL.search(words)
    return _LEVELS[found.group(1)] if found else None


def kept(words: str, with_level: bool = True) -> str:
    """The marks alone, as written, to go back on a line whose words changed."""
    marks = [found.group(0).strip() for found in MARK.finditer(words)]
    if with_level and (found := _LEVEL.search(words)):
        marks.insert(0, found.group(0).strip())
    return "".join(f" {mark}" for mark in marks)


def when(words: str) -> str:
    """The due day as this app reads one, with its time and its repeat; "" where the line has none."""
    found = next((hit for pattern in _DUE if (hit := pattern.search(words))), None)
    if found is None:
        return ""
    every = _EVERY.search(words)
    repeat = (every.group(1) or every.group(2) or "").replace(" when done", "").strip() if every else ""
    return " ".join(part for part in (found.group(1), found.group(2), repeat) if part)
