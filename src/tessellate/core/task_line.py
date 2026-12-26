"""The one shape of a task line, "- [ ] words" (L-general-3731).

What the page draws as a box (`mdList.box`, frontend/js/markdown.js) and what Python counts as a task are the same
lines, held to it by `tests/fixtures/task_lines.json`: a bullet or a number, white space, the box, then white space
or the end of the line. "- [x](url)" is a link and "-[ ] a" is prose.

A pattern here is for reading a task. Code that only strips a box off a line it already holds may allow more.
"""

from __future__ import annotations

import re

#: A lettered list draws boxes too ("a. [ ]"), so it counts.
BULLET = r"(?:[-*+]|\d{1,9}[.)]|[a-z]{1,9}\.)"
OPEN = r" "
DONE = r"[xX]"
EITHER = r"[ xX]"
#: The box alone, for a pattern that takes a list's marks off a line to quote it.
BOX = rf"\[{EITHER}\]"
_AFTER = r"(?=[ \t\r]|$)"


def head(mark: str = EITHER) -> str:
    """The pattern up to the closing bracket; group 1 is the mark. Compile with `re.M`."""
    return rf"^[ \t]*(?=[-*+0-9a-z]){BULLET}[ \t]+\[({mark})\]{_AFTER}"


def named(mark: str = EITHER) -> str:
    """A task with words: group 1 the mark, group 2 the words."""
    return head(mark) + r"[ \t]+(\S(?:[^\n]*[^ \t\r\n])?)[ \t\r]*$"


#: Every box, open or ticked, with words or without.
TASK = re.compile(head(), re.M)
OPEN_TASK = re.compile(head(OPEN), re.M)
DONE_TASK = re.compile(head(DONE), re.M)
#: A box a line still carries, to strip before its words are said; more forgiving than a reader.
LEAD = re.compile(rf"^\s*(?:{BULLET})?\s*{BOX}\s*")
#: Indent, list marker (with its space), mark and words, for a line that is rewritten in place.
PARTS = re.compile(rf"^([ \t]*)({BULLET}[ \t]+)\[({EITHER})\]{_AFTER}[ \t]*(.*)$")


def read(line: str) -> tuple[str, str, str, str] | None:
    """(indent, marker, mark, words) of a task line, or None."""
    found = PARTS.match(line.rstrip())
    return found.groups() if found else None
