"""A task list from another app in (L-general-4746): Todoist's CSV, or any CSV
with a name, a date and a project.

A task here is a `- [ ]` line in a note and a project is the note that holds
them (`task_lines`), so each project becomes one note, an indented row becomes a
sub-task and a description or comment the task's own notes. A date becomes a
reminder on that note in the task's words, which is what Tasks shows as its due
time. A date that has passed, or that no rule here reads, is kept as words under
the task and named in the import's report: nothing in the file is dropped
without a word.

Todoist's columns are the ones its help page lists: TYPE (task, section, note),
CONTENT, DESCRIPTION, PRIORITY (1 is the highest), INDENT (1 is not indented),
DATE in the person's own words, with labels written `@label` in the name. The
project is the file's own name.
"""

from __future__ import annotations

import csv
import io
import posixpath
import re
import textwrap
from dataclasses import dataclass, field
from datetime import datetime, timezone

from tessellate.entry import task_lines
from tessellate.entry.import_types import Imported, ReadResult, _text

#: What other apps call the same column, the surest name first.
_COLUMNS = {
    "name": ("task name", "task", "name", "title", "subject", "content"),
    "when": ("due date", "due", "date", "due on", "deadline"),
    "project": ("project", "projects", "list name", "list"),
    "notes": ("description", "notes", "note", "details", "content"),
    "done": ("completed", "done", "completed at", "status"),
    "priority": ("priority",),
}
_DONE = re.compile(r"^(?:true|yes|y|x|1|done|completed?|closed|\d{4}-\d\d-\d\d.*)$", re.I)
_HIGH = re.compile(r"^(?:high|highest|urgent|p1)$", re.I)
_LOW = re.compile(r"^(?:low|lowest)$", re.I)
#: A backup's file name carries the project's number after its name.
_FILE_ID = re.compile(r"\s*\[\d+\]$")
_LABEL = re.compile(r"(?:^|(?<=\s))@([\w-]+)(?=\s|$)")
#: A comment's attachment: the file itself stays with Todoist, its name comes.
_FILE = re.compile(r"\[\[file\s*(\{[^\]]{0,4000}\})\s*\]\]")
_FILE_NAME = re.compile(r'"file_name"\s*:\s*"([^"]{1,300})"')
#: How far down the names of the columns may be: some exports say a few words first.
_HEADER_ROWS = 10


@dataclass
class _Task:
    words: str
    when: str = ""
    priority: str = "normal"
    done: bool = False
    depth: int = 0
    notes: list[str] = field(default_factory=list)


def _plain(text: str) -> list[str]:
    """Lines that can sit under a task: no blank, no box and no fence, which would read as something else."""
    text = _FILE.sub(lambda m: "File: " + (name[1] if (name := _FILE_NAME.search(m[1])) else "attached"), text or "")
    lines = []
    for line in text.replace("\r", "").split("\n"):
        line = re.sub(r"^\s*(?:```|~~~).*$", "", line)
        line = re.sub(r"^(\s*(?:[-*+]|\d{1,3}[.)])\s+)\[[ xX]\]\s*", r"\1", line).rstrip()
        if line.strip():
            lines.append(line)
    return lines


def _task(words: str) -> _Task | None:
    """A task from its name: one line, labels as tags, and a very long one cut with the whole in its notes."""
    words = " ".join((words or "").split()).removeprefix("* ")
    words = task_lines.shown(_LABEL.sub(r"#\1", words))
    if not words:
        return None
    if len(words) <= task_lines.MAX_TASK:
        return _Task(words)
    short = textwrap.shorten(words, task_lines.MAX_TASK, placeholder="…")
    return _Task(short if len(short) > 1 else words[: task_lines.MAX_TASK], notes=[words])


def _due(task: _Task, now: datetime) -> tuple[dict | None, str]:
    """The reminder a date makes, or None and why it is only kept as words."""
    from tessellate.ai.recognise_reminders import parse_reminder_text

    #: "every! 3 days" is Todoist's "after it is done"; the repeat itself reads the same.
    said = " ".join(task.when.replace("every!", "every").split())
    read = parse_reminder_text(f"Task {said}", now)
    if read is None or (read["due_at"] is None and "passed" not in read.get("ask", "")):
        return None, "was not read as a date"
    at = read["due_at"]
    if at is None:
        return None, "has passed"
    at = at if at.tzinfo else at.replace(tzinfo=now.tzinfo)
    if at <= now:
        return None, "has passed"
    return {"text": task.words, "due_at": at.astimezone(timezone.utc), "priority": task.priority,
            "recurring": read.get("recurring", "none")}, ""


class _Project:
    """One project on its way to a note: its lines, its reminders and what to say about them."""

    def __init__(self, title: str, now: datetime) -> None:
        self.title, self.now = title, now
        self.parts: list[_Task | str] = []
        self.due: list[dict] = []
        self.said: list[str] = []

    @property
    def tasks(self) -> list[_Task]:
        return [part for part in self.parts if isinstance(part, _Task)]

    def _dated(self, task: _Task) -> None:
        if not task.when or task.done:
            return
        reminder, why = _due(task, self.now)
        if reminder:
            self.due.append(reminder)
        else:
            task.notes.append(f"Due: {task.when}")
            self.said.append(f"{self.title}, {task.words}: its date, {task.when}, {why}, so it is kept as words under the task")

    def imported(self) -> Imported:
        lines: list[str] = []
        depth = -1
        for part in self.parts:
            if isinstance(part, str):
                lines += ["", part, ""]
                depth = -1
                continue
            self._dated(part)
            depth = min(part.depth, depth + 1)  # a sub-task whose parent is not in the file stands on its own
            pad = "  " * depth
            mark = f" !{part.priority}" if part.priority != "normal" else ""
            lines.append(f"{pad}- [{'x' if part.done else ' '}] {part.words}{mark}")
            lines += [f"{pad}  {line}" for line in part.notes]
        body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        names = ", ".join(task.words for task in self.tasks[:4])
        count = len(self.tasks)
        dated = f", {len(self.due)} with a reminder" if self.due else ""
        return Imported(
            key=" ".join(self.title.casefold().split()), title=self.title, body=f"# {self.title}\n\n{body}",
            snippet=f"{count} task{'' if count == 1 else 's'}{dated}: {names}", due=self.due, said=self.said,
        )


def _todoist_columns(task: _Task, row: dict[str, str]) -> None:
    """A Todoist row's own columns, onto its task."""
    indent = row.get("indent", "")
    task.depth = max(0, int(indent) - 1) if indent.isdigit() else 0
    #: Todoist has four steps and Tasks three: its first is high, the rest have no mark.
    task.priority = "high" if row.get("priority") == "1" else "normal"
    task.when = row.get("date", "")
    task.notes += _plain(row.get("description", ""))
    if row.get("deadline"):
        task.notes.append(f"Deadline: {row['deadline']}")


def _todoist(rows: list[dict], project: _Project) -> None:
    for row in rows:
        kind = (row.get("type") or "").strip().lower()
        words = row.get("content") or ""
        if kind == "section" and words.strip():
            project.parts.append("## " + " ".join(words.split()))
        elif kind == "note" and words.strip():
            last = project.parts[-1] if project.parts else None
            if isinstance(last, _Task):
                last.notes += _plain(words)
            else:
                project.parts += _plain(words)
        elif kind == "task" and (task := _task(words)):
            _todoist_columns(task, {key: value.strip() for key, value in row.items() if isinstance(value, str)})
            project.parts.append(task)


def _columns(header: list[str]) -> dict[str, str]:
    """Which column holds what, each used once."""
    found: dict[str, str] = {}
    for part, names in _COLUMNS.items():
        for name in names:
            if name in header and name not in found.values():
                found[part] = name
                break
    return found


def _any_list(rows: list[dict], columns: dict[str, str], title: str, now: datetime) -> list[_Project]:
    projects: dict[str, _Project] = {}
    for row in rows:
        cell = {part: (row.get(name) or "").strip() for part, name in columns.items()}
        task = _task(cell["name"])
        if task is None:
            continue
        task.when, task.done = cell.get("when", ""), bool(_DONE.match(cell.get("done", "")))
        level = cell.get("priority", "")
        task.priority = "high" if _HIGH.match(level) else "low" if _LOW.match(level) else "normal"
        task.notes += _plain(cell.get("notes", ""))
        name = " ".join(cell.get("project", "").split())[:120] or title
        projects.setdefault(name.casefold(), _Project(name, now)).parts.append(task)
    return list(projects.values())


def _table(text: str) -> tuple[list[str], list[dict]] | None:
    """The names of the columns, lower case, and the rows under them; None when no row names a task."""
    first = text.split("\n", 1)[0]
    #: A spreadsheet set to a comma for decimals writes its CSV with semicolons.
    lines = list(csv.reader(io.StringIO(text, newline=""), delimiter=";" if first.count(";") > first.count(",") else ","))
    for at, line in enumerate(lines[:_HEADER_ROWS]):
        header = [" ".join(cell.lower().split()) for cell in line]
        if len(line) > 1 and "name" in _columns(header):
            return header, [dict(zip(header, row)) for row in lines[at + 1 :]]
    return None


def read(files: list[tuple[str, bytes]], now: datetime) -> ReadResult:
    """A note per project from every CSV here. `now` is the person's own clock: "tomorrow" is theirs."""
    result = ReadResult()
    for name, data in files:
        if not name.lower().endswith(".csv"):
            result.skipped.append(f"{name}: not a CSV file")
            continue
        text = _text(data)
        try:
            table = _table(text.lstrip("\ufeff")) if text is not None else None
        except csv.Error:
            table = None
        if table is None:
            result.skipped.append(f"{name}: no column names a task")
            continue
        header, rows = table
        title = _FILE_ID.sub("", posixpath.splitext(posixpath.basename(name))[0]).strip() or "Tasks"
        if "type" in header and "content" in header:
            project = _Project(title, now)
            _todoist(rows, project)
            projects = [project]
        else:
            projects = _any_list(rows, _columns(header), title, now)
        kept = [project.imported() for project in projects if project.tasks]
        if not kept:
            result.skipped.append(f"{name}: no tasks in it")
        result.notes += kept
    return result
