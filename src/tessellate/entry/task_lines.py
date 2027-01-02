"""Tasks are checklist lines in notes (L-general-992, the owner 2026-12-20).

No table of its own: the note's text is the record, so a task made here is
the same `- [ ]` line the editor, an export and a search already read.

- A **task** is a box line; its **sub-tasks** are the boxes indented under it.
- A **project** is the note that holds the boxes, named by its first line.
- **Someday** is the word `#someday` on a line (the line and what is under
  it), or the note's `someday` tag (every task in it).
- A **reminder** on the note whose words are a task's is that task's due time
  (`api/routes_note_tasks.py` joins them; ticking either ticks the other).

This module is text in, text out. A task is named by its line number and its
words together: the line says where, the words prove it is still that task,
and a line that moved is found again by its words when they are in one place.
"""

from __future__ import annotations

import re

from tessellate.core import task_line, task_marks
from tessellate.entry.manager_text import wiki_plain

_BOX = task_line.PARTS
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_SOMEDAY = re.compile(r"(?:^|(?<=\s))#someday\b[ \t]*", re.I)
_PRIORITY = re.compile(r"(?:^|(?<=\s))!(high|low)\b[ \t]*", re.I)
#: The citation the Summarise pass writes after a line it filled in:
#: `, from “the words it came from”`. Read off before the line's due is
#: parsed, so a quoted "by Friday" never sets a reminder's day.
#: Read by hand, not one regex: a `[^”]*` tried from every "from “" in a
#: long line is quadratic (CodeQL polynomial regex).
_CITE_OPEN = re.compile(r"from[ \t]+“")
SOMEDAY_TAG = "someday"
MAX_TASK = 300


def _indent(lead: str) -> int:
    return len(lead.replace("\t", "    "))


def shown(words: str) -> str:
    """A task's words without the someday and priority marks, nor another app's dates (`core/task_marks.py`)."""
    return task_marks.without(_PRIORITY.sub("", without_someday(words))).strip()


def without_someday(words: str) -> str:
    return _SOMEDAY.sub("", words)


def strip_cite(text: str) -> str:
    """The line without its `, from “...”` tail: the first "from “" after the
    line's second-last closing quote, with the comma and spaces before it."""
    text = text or ""
    said = text.removesuffix("\n").rstrip(" \t")
    if not said.endswith("”"):
        return text.strip()
    found = _CITE_OPEN.search(said, said.rfind("”", 0, len(said) - 1) + 1)
    if not found:
        return text.strip()
    head = said[: found.start()].rstrip(" \t")
    return head.removesuffix(",").strip()


def said(words: str) -> str:
    """A task as a reminder says it: no marks, a link by the words it draws, and not the citation a summary wrote."""
    return wiki_plain(strip_cite(shown(words)))


def key(words: str) -> str:
    """What joins a reminder to its task: the two say the same words. Every reader of the join asks this."""
    return " ".join(said(words).split())[:MAX_TASK].rstrip().casefold()


def without_marks(text: str) -> str:
    """Prose that quotes task lines, without their priority marks (L-general-4703)."""
    if "!high" not in text.lower() and "!low" not in text.lower():
        return text
    return "\n".join(_PRIORITY.sub("", line).rstrip() for line in text.split("\n"))


def _priority(words: str) -> str:
    found = _PRIORITY.search(words)
    return found.group(1).lower() if found else task_marks.level(words) or "normal"


def _marks(words: str, priority: str | None = None) -> str:
    """The marks a line keeps when its words change: priority, another app's dates, then someday."""
    theirs = priority is None and not _PRIORITY.search(words)  # its own sign says it already
    level = ("" if theirs else _priority(words)) if priority is None else priority
    return (f" !{level}" if level in ("high", "low") else "") + task_marks.kept(words, theirs) + (" #someday" if _SOMEDAY.search(words) else "")


def _boxes(text: str):  # noqa: ANN202
    """(line number, regex match) for every box line outside a fenced block."""
    fenced = False
    for number, line in enumerate((text or "").split("\n")):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (found := _BOX.match(line)):
            yield number, found


def has_task(text: str | None) -> bool:
    """Whether a text holds a checkbox line, ticked or not (`has:task`)."""
    return any(True for _box in _boxes(text or ""))


def _continued(lines: list[str], start: int, depth: int) -> int:
    """The last line after `start` that is indented past `depth`: what markdown keeps under the item."""
    last = start
    for number in range(start + 1, len(lines)):
        line = lines[number]
        if not line.strip():
            continue
        if _indent(line[: len(line) - len(line.lstrip())]) <= depth:
            break
        last = number
    return last


def _block(text: str, number: int, depth: int) -> int:
    """The last line of the task at `number`: its notes and its sub-tasks."""
    last = number
    for later, box in _boxes(text):
        if later > number:
            if _indent(box.group(1)) <= depth:
                break
            last = later
    return _continued(text.split("\n"), last, depth)


def _pad(found: re.Match) -> str:
    """The indent of what is written under a task: its own, past the list marker."""
    return found.group(1) + " " * len(found.group(2))


def _notes_end(lines: list[str], number: int, depth: int) -> int:
    """The last of the task's note lines: indented, one after another, neither a box nor a fence."""
    last = number
    for later in range(number + 1, len(lines)):
        line = lines[later]
        lead = line[: len(line) - len(line.lstrip())]
        if not line.strip() or _indent(lead) <= depth or _BOX.match(line) or _FENCE.match(line):
            break
        last = later
    return last


def _notes(lines: list[str], number: int, found: re.Match) -> str:
    pad = _indent(_pad(found))
    end = _notes_end(lines, number, _indent(found.group(1)))
    out = []
    for line in lines[number + 1 : end + 1]:
        lead = len(line) - len(line.lstrip())
        out.append(" " * max(0, _indent(line[:lead]) - pad) + line[lead:].rstrip())
    return "\n".join(out)


def parse(text: str) -> list[dict]:
    """The note's tasks as a tree: `{line, text, done, priority, someday, notes, children}`."""
    lines = (text or "").split("\n")
    roots: list[dict] = []
    stack: list[tuple[int, dict]] = []
    for number, found in _boxes(text):
        #: A template's waiting `- [ ] ` is not a task yet (audit a3).
        if not shown(found.group(4)):
            continue
        depth = _indent(found.group(1))
        while stack and stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1] if stack else None
        task = {
            "line": number,
            "text": shown(found.group(4)),
            "done": found.group(3) != " ",
            "priority": _priority(found.group(4)),
            "someday": bool(_SOMEDAY.search(found.group(4))) or bool(parent and parent["someday"]),
            "notes": _notes(lines, number, found),
            "children": [],
        }
        (parent["children"] if parent else roots).append(task)
        stack.append((depth, task))
    return roots


def is_empty_list(text: str) -> bool:
    """Headings over empty boxes and nothing else: a project waiting for its first task. A template with words of
    its own is not one."""
    boxed = False
    for line in (text or "").split("\n"):
        found = _BOX.match(line)
        if found and not found.group(4).strip():
            boxed = True
        elif line.strip() and not re.match(r"#{1,6}\s", line):
            return False
    return boxed


def retitle(text: str, name: str) -> str:
    """The project's name: the note's heading changed, or one put above a note that opens on something else."""
    name = _one_line(name)
    if not name:
        raise ValueError("A project needs a name.")
    lines = (text or "").split("\n")
    for number, line in enumerate(lines):
        if line.strip():
            if found := re.match(r"(#{1,6})\s", line):
                lines[number] = f"{found.group(1)} {name}"
                return "\n".join(lines)
            break
    return f"# {name}\n\n{text}"


def flat(tasks: list[dict]):  # noqa: ANN201
    for task in tasks:
        yield task
        yield from flat(task["children"])


def counts(tasks: list[dict], parked: bool = False) -> dict:
    """Open, done and someday; a parked note's open tasks are all someday."""
    out = {"open": 0, "done": 0, "someday": 0}
    for task in flat(tasks):
        out["done" if task["done"] else "someday" if parked or task["someday"] else "open"] += 1
    return out


def _find(text: str, line: int, words: str) -> tuple[int, re.Match]:
    """The box at `line` when it still says `words`, else the one box that does."""
    wanted = shown(words).casefold()
    same = [(number, found) for number, found in _boxes(text) if shown(found.group(4)).casefold() == wanted]
    for number, found in same:
        if number == line:
            return number, found
    if len(same) == 1:
        return same[0]
    raise LookupError("That task is no longer in the note.")


def _rewritten(text: str, number: int, line: str) -> str:
    lines = text.split("\n")
    lines[number] = line.rstrip("\r") + "\r" * lines[number].endswith("\r")  # a CRLF note stays one
    return "\n".join(lines)


def tick(text: str, line: int, words: str, done: bool) -> str:
    number, found = _find(text, line, words)
    said, mark = found.string, "x" if done else " "  # only the box changes
    return _rewritten(text, number, said[: found.start(3)] + mark + said[found.end(3) :])


def park(text: str, line: int, words: str, someday: bool) -> str:
    number, found = _find(text, line, words)
    said = shown(found.group(4)) + _marks(found.group(4), None).replace(" #someday", "") + (" #someday" if someday else "")
    return _rewritten(text, number, f"{found.group(1)}{found.group(2)}[{found.group(3)}] {said}")


def _one_line(words: str) -> str:
    return " ".join((words or "").split())[:MAX_TASK]


def add(text: str, words: str, under: tuple[int, str] | None = None) -> str:
    """A new open task: under its parent after the parent's last sub-task, or
    after the note's last top-level run of boxes, or at the end of the note."""
    words = _one_line(words)
    if not words:
        raise ValueError("A task needs some words.")
    lines = (text or "").split("\n")
    boxes = list(_boxes(text))
    #: A project's one waiting box takes its first task.
    if under is None and boxes and is_empty_list(text):
        number, found = boxes[0]
        lines[number] = f"{found.group(1)}{found.group(2)}[ ] {words}"
        return "\n".join(lines)
    if under is not None:
        number, found = _find(text, *under)
        lines.insert(_block(text, number, _indent(found.group(1))) + 1, f"{_pad(found)}- [ ] {words}")
        return "\n".join(lines)
    if boxes:
        number, found = boxes[-1]
        lines.insert(_continued(lines, number, _indent(found.group(1))) + 1, f"- [ ] {words}")
        return "\n".join(lines)
    return (text or "").rstrip("\n") + f"\n\n- [ ] {words}"


def rename(text: str, line: int, words: str, new: str) -> str:
    """The task's words changed; its box, its place and a `#someday` on it stay."""
    number, found = _find(text, line, words)
    said = _one_line(new)
    if not said:
        raise ValueError("A task needs some words.")
    return _rewritten(text, number, f"{found.group(1)}{found.group(2)}[{found.group(3)}] {said}{_marks(found.group(4))}")


def prioritise(text: str, line: int, words: str, level: str) -> str:
    """`!high` or `!low` written on the line, or taken off for `normal`."""
    if level not in ("high", "low", "normal"):
        raise ValueError("Priority is high, low or normal.")
    number, found = _find(text, line, words)
    said = shown(found.group(4)) + _marks(found.group(4), level)
    return _rewritten(text, number, f"{found.group(1)}{found.group(2)}[{found.group(3)}] {said}")


def _span(text: str, line: int, words: str) -> tuple[int, int]:
    """The task's first line and the last of its notes and sub-tasks."""
    number, found = _find(text, line, words)
    return number, _block(text, number, _indent(found.group(1)))


def annotate(text: str, line: int, words: str, notes: str) -> str:
    """The free-text notes under a task, written as indented lines; blank lines would end them, so none is kept."""
    number, found = _find(text, line, words)
    said = [part.rstrip() for part in (notes or "").replace("\r", "").split("\n") if part.strip()]
    if any(_BOX.match(part) or _FENCE.match(part) for part in said):
        raise ValueError("Notes are plain words: a checkbox is a sub-task, and a code fence does not fit here.")
    lines = text.split("\n")
    end = _notes_end(lines, number, _indent(found.group(1)))
    lines[number + 1 : end + 1] = [_pad(found) + part for part in said]
    return "\n".join(lines)


def _parents(tasks: list[dict], parent: int | None = None):  # noqa: ANN202
    for task in tasks:
        yield task["line"], parent
        yield from _parents(task["children"], task["line"])


def move(text: str, line: int, words: str, target_line: int, target_words: str, after: bool = False) -> str:
    """The task, with its notes and sub-tasks, put before (or after) a task of the same list."""
    number, found = _find(text, line, words)
    target, other = _find(text, target_line, target_words)
    parents = dict(_parents(parse(text)))
    if parents[number] != parents[target]:
        raise ValueError("A task moves among the tasks of its own list.")
    if number == target:
        return text
    lines = text.split("\n")
    end = _block(text, number, _indent(found.group(1)))
    taken = lines[number : end + 1]
    at = _block(text, target, _indent(other.group(1))) + 1 if after else target
    if at > end:
        at -= len(taken)
    del lines[number : end + 1]
    lines[at:at] = taken
    return "\n".join(lines)


def remove(text: str, line: int, words: str) -> str:
    """The task's line, its notes and its sub-tasks; the rest of the note as it was."""
    number, last = _span(text, line, words)
    lines = text.split("\n")
    del lines[number : last + 1]
    return "\n".join(lines)


def block(text: str, line: int, words: str) -> list[str]:
    """What `remove` takes out, as lines at the left edge: the task, its marks and what is under it."""
    number, last = _span(text, line, words)
    lines = text.split("\n")[number : last + 1]
    lead = lines[0][: len(lines[0]) - len(lines[0].lstrip())]
    return [each.removeprefix(lead) for each in lines]


def add_block(text: str, lines: list[str]) -> str:
    """`block`'s lines put where `add` puts a new top-level task."""
    into = (text or "").split("\n")
    boxes = list(_boxes(text))
    if not boxes:
        return (text or "").rstrip("\n") + "\n\n" + "\n".join(lines)
    number, found = boxes[-1]
    at = _continued(into, number, _indent(found.group(1))) + 1
    into[at:at] = lines
    return "\n".join(into)
