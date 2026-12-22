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

_BOX = re.compile(r"^([ \t]*)((?:[-*+]|\d{1,3}[.)])[ \t]+)\[([ xX])\][ \t]*(.*)$")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_SOMEDAY = re.compile(r"(?:^|(?<=\s))#someday\b[ \t]*", re.I)
_PRIORITY = re.compile(r"(?:^|(?<=\s))!(high|low)\b[ \t]*", re.I)
SOMEDAY_TAG = "someday"
MAX_TASK = 300


def _indent(lead: str) -> int:
    return len(lead.replace("\t", "    "))


def shown(words: str) -> str:
    """A task's words without the someday and priority marks."""
    return _PRIORITY.sub("", _SOMEDAY.sub("", words)).strip()


def _priority(words: str) -> str:
    found = _PRIORITY.search(words)
    return found.group(1).lower() if found else "normal"


def _marks(words: str, priority: str | None = None) -> str:
    """The marks a line keeps when its words change: priority, then someday."""
    level = _priority(words) if priority is None else priority
    return (f" !{level}" if level in ("high", "low") else "") + (" #someday" if _SOMEDAY.search(words) else "")


def _boxes(text: str):  # noqa: ANN202
    """(line number, regex match) for every box line outside a fenced block."""
    fenced = False
    for number, line in enumerate((text or "").split("\n")):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (found := _BOX.match(line)):
            yield number, found


def parse(text: str) -> list[dict]:
    """The note's tasks as a tree: `{line, text, done, someday, children}`."""
    roots: list[dict] = []
    stack: list[tuple[int, dict]] = []
    for number, found in _boxes(text):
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
            "children": [],
        }
        (parent["children"] if parent else roots).append(task)
        stack.append((depth, task))
    return roots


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
    lines[number] = line
    return "\n".join(lines)


def tick(text: str, line: int, words: str, done: bool) -> str:
    number, found = _find(text, line, words)
    mark = "x" if done else " "
    return _rewritten(text, number, f"{found.group(1)}{found.group(2)}[{mark}] {found.group(4)}".rstrip())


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
    if under is not None:
        number, found = _find(text, *under)
        depth = _indent(found.group(1))
        last = number
        for later, box in boxes:
            if later > number:
                if _indent(box.group(1)) <= depth:
                    break
                last = later
        lead = found.group(1) + " " * len(found.group(2))
        lines.insert(last + 1, f"{lead}- [ ] {words}")
        return "\n".join(lines)
    if boxes:
        lines.insert(boxes[-1][0] + 1, f"- [ ] {words}")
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
    """The task's first line and the last box indented under it."""
    number, found = _find(text, line, words)
    depth = _indent(found.group(1))
    last = number
    for later, box in _boxes(text):
        if later > number:
            if _indent(box.group(1)) <= depth:
                break
            last = later
    return number, last


def remove(text: str, line: int, words: str) -> str:
    """The task's line and the boxes indented under it; the rest of the note as it was."""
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
    at = boxes[-1][0] + 1
    into[at:at] = lines
    return "\n".join(into)
