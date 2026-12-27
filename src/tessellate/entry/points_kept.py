"""The note "To raise with <name>": the points kept for a person until you meet (L-general-8508).

An ordinary note, so its lines are read and edited like any other. Whose it is stands in its properties as a link with
the contact's number, `raise with: "[[@Sam Lee#12|@Sam Lee]]"`, and that number alone says it: a name is never looked
up, so the points of somebody private or gone are not shown for another person of that name. Only a join hands them on:
the one kept goes first in the property and the one they were for stays behind it, which is what parting takes back."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.core.database import Entry
from tessellate.entry import editing, manager_private, moving, people, private_space, properties
from tessellate.entry.manager_text import bare_line, plain_label, readable_content
from tessellate.entry.schemas import EntryUpdate
from tessellate.repo import references
from tessellate.repo.contacts import Contact

TITLE = "To raise with "
PROPERTY = "raise with"
#: On a note made private because its person was: what makes it ordinary again with them, and leaves one you hid alone.
WITH_THEM = "private with them"
LINK = re.compile(r"^\[\[@(?P<name>[^\]|#]+)#(?P<id>\d{1,12})(?:\|[^\]]*)?\]\]$")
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


def _links(note: Entry) -> list[re.Match]:
    """Whom the note is for, then whom it was for before each join; [] for any other note."""
    values = properties.split(readable_content(note) or "")[0].get(PROPERTY) or []
    return [link for value in values if (link := LINK.match(value.strip()))]


def _is(link: re.Match, number: int, names: Iterable[str]) -> bool:
    #: The name too: a note that came from another computer holds that one's numbers.
    return int(link["id"]) == number and link["name"].strip().casefold() in {people.mention_key(n).casefold() for n in names}


def every(session: Session) -> dict[int, tuple[Entry, re.Match]]:
    """Each note kept for somebody by its id, with the link that says for whom."""
    rows = [(note, _links(note)) for note in references.entries_holding(session, f"%{PROPERTY}:%") if not note.is_board]
    return {note.id: (note, links[0]) for note, links in rows if links}


def theirs(kept: dict[int, tuple[Entry, re.Match]], directory: people.Directory, contact_id: int) -> list[Entry]:
    """The ones kept for this contact, the oldest first; none for a private one, whom `directory` leaves out."""
    person = next((p for p in directory.people if p.contact == contact_id), None)
    return [note for note, link in kept.values() if person and _is(link, contact_id, person.names)]


def of(session: Session, contact: Contact) -> list[Entry]:
    return theirs(every(session), people.known(session), contact.id)


def came_with_a_join(note: Entry) -> bool:
    return len(_links(note)) > 1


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
    """The note's text with that line taken out; None when nothing but the title the app gave it would be left."""
    lines = (point.entry.content or "").splitlines()
    left = "\n".join([*lines[: point.line], *lines[point.line + 1 :]])
    said = [line for line in properties.strip(left).splitlines() if line.strip()]
    return left if [line for line in said if not plain_label(line, 200).startswith(TITLE)] else None


def _for(note: Entry, contact: Contact, before: list[str]) -> str:
    """The note's text as theirs, by the name they have now; a title the app gave it takes that name."""
    found, body = properties.split(note.content or "")
    link = _links(note)[0]
    title, rest = (body.split("\n", 1) + [""])[:2]
    if plain_label(title, 200).casefold() == f"{TITLE}{link['name'].strip()}".casefold():
        title = f"# {TITLE}{contact.name}"
    found.pop(WITH_THEM, None)
    return properties.write(f"{title}\n{rest}", {**found, PROPERTY: [_link(contact.name, contact.id), *before]})


def _earlier(note: Entry) -> list[str]:
    return [link[0] for link in _links(note)[1:]]


def _write(session: Session, note: Entry, content: str) -> None:
    if content != note.content:
        editing.update(session, note, EntryUpdate(content=content))


def renamed(session: Session, contact: Contact, old: str) -> None:
    """Their notes take the new name with them, in the link and in the title the app gave it. A private contact's name
    is written nowhere, so theirs wait until they are ordinary again (`opened`)."""
    if old == contact.name or people.hidden(session, contact):
        return
    for note, link in every(session).values():
        if _is(link, contact.id, [old]):
            _write(session, note, _for(note, contact, _earlier(note)))


def joined(session: Session, notes: list[Entry], keep: Contact) -> None:
    """The notes of a contact just joined into `keep` are theirs, and still say whose they were."""
    for note in notes:
        found, body = properties.split(note.content or "")
        links = [_link(keep.name, keep.id), *(link[0] for link in _links(note))]
        _write(session, note, properties.write(body, {**found, PROPERTY: links}))


def parted(session: Session, keep: Contact, other: Contact) -> None:
    """The notes that came with `other` go back with them; what was added since for `keep` is in a note of its own."""
    for note, link in every(session).values():
        before = _earlier(note)
        if int(link["id"]) == keep.id and before and int(LINK.match(before[0])["id"]) == other.id:
            found, body = properties.split(note.content or "")
            _write(session, note, properties.write(body, {**found, PROPERTY: before}))


def _with_them(session: Session, contact: Contact) -> list[Entry]:
    """The notes that went private with them."""
    return [
        note for note in references.sealed_entries(session)
        if (links := _links(note)) and int(links[0]["id"]) == contact.id and WITH_THEM in properties.split(readable_content(note) or "")[0]
    ]


def _mark(session: Session, notes: list[Entry]) -> None:
    for note in notes:
        found, body = properties.split(note.content or "")
        _write(session, note, properties.write(body, {**found, WITH_THEM: True}))


def shut(session: Session, notes: list[Entry]) -> None:
    """Their person was made private: the title names them, so the notes go private too."""
    _mark(session, notes)
    for note in notes:
        manager_private.set_private(session, note, True)


def opened(session: Session, contact: Contact) -> None:
    """Ordinary again: so are the notes that went private with them, under the name they have now."""
    if people.hidden(session, contact):
        return
    for note in _with_them(session, contact):
        manager_private.set_private(session, note, False)
        _write(session, note, _for(note, contact, _earlier(note)))


def going(session: Session, contact: Contact, into_private: bool) -> list[int]:
    """The notes that go where they go, asked before they move to another space."""
    notes = of(session, contact)
    if into_private:
        _mark(session, notes)
    return [note.id for note in [*notes, *_with_them(session, contact)]]


def gone_to(session: Session, contact: Contact, notes: list[int], space_id: str) -> None:
    """Into their person's new space, sealed by a private one as they are, and opened on the way out if they are."""
    leaving = private_space.leaving_ids(session, space_id, notes)
    moving.to_space(session, space_id, notes)
    private_space.after_leaving(session, leaving, keep_private=True)
    if leaving:
        opened(session, contact)
