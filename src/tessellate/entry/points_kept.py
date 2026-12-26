"""The note "To raise with <name>": the points kept for a person until you meet (L-general-8508).

An ordinary note, so its lines are read and edited like any other. Whose it is stands in its properties as a link with
the contact's number, `raise with: "[[@Sam Lee#12|@Sam Lee]]"`: two people of one name each have their own, and a new
name or two contacts made one loses nothing."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.core.database import Entry
from tessellate.entry import editing, people, properties
from tessellate.entry.manager_text import bare_line, plain_label
from tessellate.entry.schemas import EntryUpdate
from tessellate.repo import references
from tessellate.repo.contacts import Contact

TITLE = "To raise with "
PROPERTY = "raise with"
#: A line of a list, its words in the one group.
ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(.*)$")


@dataclass(frozen=True)
class Point:
    entry: Entry
    #: The line of the whole note, and its words as written after the bullet.
    line: int
    raw: str
    #: As a page shows them: no marks, no link's address.
    text: str


def _link(name: str, number: int) -> str:
    plain = people.mention_key(name)
    return f"[[@{plain}#{number}|@{plain}]]"


def _whose(note: Entry) -> str:
    """The link in the note's own property, "" for any other note."""
    return (properties.split(note.content or "")[0].get(PROPERTY) or [""])[0].strip()


def every(session: Session, directory: people.Directory) -> dict[int, tuple[Entry, people.Person | None]]:
    """Each note kept for somebody by its id, with the person it is for (None for one no longer there, or private)."""
    rows = [(note, _whose(note)) for note in references.entries_holding(session, f"%{PROPERTY}:%") if not note.is_board]
    return {note.id: (note, directory.named(link)) for note, link in rows if link}


def of(session: Session, contact: Contact) -> list[Entry]:
    """The notes kept for them, the oldest first: two where two contacts were made one."""
    return [note for note, person in every(session, people.known(session)).values() if person and person.contact == contact.id]


def points(notes: list[Entry]) -> Iterator[Point]:
    """Every open line of those notes, in order."""
    for note in notes:
        whole = note.content or ""
        body = properties.strip(whole).splitlines()
        first = len(whole.splitlines()) - len(body)
        for number, line in enumerate(body, first):
            task, item = task_line.read(line), ITEM.match(line)
            if item and not (task and task[2] in "xX") and (text := bare_line(line)):
                yield Point(note, number, item[1], text)


def new(contact: Contact, line: str) -> str:
    """The text of a first note for them."""
    return properties.write(f"# {TITLE}{contact.name}\n\n- {line}", {PROPERTY: _link(contact.name, contact.id)})


def add(session: Session, note: Entry, line: str, at: int | None = None) -> None:
    """One more point, last or on line `at` of the note."""
    lines = (note.content or "").rstrip().splitlines()
    #: Never above the title: the note may have been written in since the line was taken out.
    lowest = next((p.line for p in points([note])), len(lines))
    lines.insert(len(lines) if at is None else min(max(at, lowest), len(lines)), f"- {line}")
    editing.update(session, note, EntryUpdate(content="\n".join(lines)))


def without(point: Point) -> str | None:
    """The note's text with that line taken out; None when nothing but its title would be left."""
    lines = (point.entry.content or "").splitlines()
    left = "\n".join([*lines[: point.line], *lines[point.line + 1 :]])
    said = [line for line in properties.strip(left).splitlines() if line.strip()]
    return left if said[1:] else None


def renamed(session: Session, contact: Contact, old: str) -> None:
    """Their note takes the new name with them, in its link and in the title the app gave it. A private contact's name
    is written nowhere, so their old note stays as it is."""
    if old == contact.name or people.hidden(session, contact):
        return
    was = _link(old, contact.id)
    for note in references.entries_holding(session, f"%{PROPERTY}:%#{contact.id}|%"):
        if _whose(note) != was:
            continue
        found, body = properties.split(note.content or "")
        title, rest = (body.split("\n", 1) + [""])[:2]
        title = f"# {TITLE}{contact.name}" if plain_label(title, 200) == f"{TITLE}{old}" else title
        editing.update(session, note, EntryUpdate(content=properties.write(f"{title}\n{rest}", {**found, PROPERTY: _link(contact.name, contact.id)})))
