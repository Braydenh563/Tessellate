"""What kind of line a note's line is, said once (L-general-136).

A checkbox line (`- [ ] call the dentist`) is a task wherever a reader meets it. The Questions view took
`- [ ] Is this a todo?` for a question and showed the raw box, while its own empty state says a to-do is not
a question; three readers each carried their own checkbox regex. This is the one: `kind` classifies a line,
and `task_line` is the match the readers use. A checkbox line is dropped from the Questions candidates whole,
so no marker reaches the view. Text only, no database, no imports from the readers.
"""

from __future__ import annotations

import re

#: A checkbox line, ticked or not: a bullet, then `[ ]` or `[x]`.
TASK_LINE = re.compile(r"^[ \t]*[-*+][ \t]*\[[ xX]\]", re.M)
#: The same, open only.
OPEN_TASK_LINE = re.compile(r"^[ \t]*[-*+][ \t]*\[ \]", re.M)


def kind(line: str) -> str:
    """`open_task`, `done_task`, `item` (a bullet or a number) or `text`."""
    if OPEN_TASK_LINE.match(line):
        return "open_task"
    if TASK_LINE.match(line):
        return "done_task"
    if re.match(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]", line):
        return "item"
    return "text"


def task_line(line: str) -> bool:
    """A checkbox line of either state."""
    return TASK_LINE.match(line) is not None
