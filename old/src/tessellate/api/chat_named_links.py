"""The stored items an answer names, made into links and into Matching records (the owner,
2026-12-22: "there was no card or hyperlink to go to the reminder or do anything. all app items
and things should be able to show in the matching records").

One pass over the finished words rather than a link in each writer: the composer, a command's
answer and a model all name a reminder or a goal in their own sentences. Notes are not linked
here: their writers link them (`#/notes/N`) and `chat_pool_linked` lists them."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.api import chat_items
from tessellate.search import extras
from tessellate.search.index_read import titles

#: An index source to the address of its items (router.js `ROUTE_OBJECTS`) and their kind.
#: A source with no line has no view of its own to open.
SOURCES = {
    "reminders": ("reminder", "#/reminders/"),
    "goals": ("goal", "#/notes/goals/"),
    "documents": ("document", "#/docs/"),
    "diagrams": ("diagram", "#/docs/"),
    "code_files": ("code", "#/docs/"),
    "bookmarks": ("bookmark", "#/library/links/"),
    "boards": ("board", "#/library/board/"),
    "maps": ("map", "#/library/board/"),
    "media_images": ("image", "#/library/image/"),
    "attachment_images": ("image", "#/library/file/"),
    "attachments": ("file", "#/library/file/"),
    "recordings": ("recording", "#/library/recording/"),
    "contacts": ("contact", "#/library/contacts/"),
}
#: Listed when linked, never matched by name: a chat is named by its first question.
_LISTED_ONLY = {"conversations": ("chat", "#/chat/")}
_ADDRESS = re.compile(r"\]\((#/(?:reminders|notes/goals|docs|chat|library/(?:links|board|image|file|recording|contacts))/)(\d+)\)")
#: Where no link goes: a fence, inline code, a [[link]], a link or picture, a tag, a web address, a heading.
_KEPT = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`|\[\[[^\[\]\n]*\]\]|!?\[[^\]\n]*\]\([^)\n]*\)|<[^>\n]+>|https?://\S+|^#{1,6} [^\n]*", re.S | re.M)
#: A short name is linked only where it stands as a name: at the start of a row, cell,
#: quote or bold run (or after "goal"/"reminder"), and followed by the end of one.
_BEFORE = re.compile(r"(?:^|[-*|“\"(:]|\b(?:goal|reminder|document|board|file|recording|bookmark|map))[ \t]*$", re.M)
_AFTER = re.compile(r"[ \t]*(?:$|[*|”\"():,.;])", re.M)
#: How many of the newest items are looked for in one answer.
_POOL = 3000


def _named_anywhere(name: str) -> bool:
    return len(name) >= 24 or len(name.split()) >= 4


def _candidates(session: Session, text: str) -> list[tuple[str, str, bool]]:
    """(name, address, linked wherever it stands) of every item `text` could name, the longest name first, so
    "Harbor survey notes" is not cut at "Harbor survey". A name that is also a note's is left to the note."""
    low = text.lower()
    rows = titles(session, ["note", *{kind for kind, _ in SOURCES.values()}], _POOL)
    rows += [("contact", "contacts", contact.id, contact.name) for contact, _ in extras.contacts(session)]
    notes = {str(title).strip().lower() for kind, _, _, title in rows if kind == "note"}
    out = []
    for _kind, source, ref_id, title in sorted(rows, key=lambda row: -len(str(row[3]))):
        name = str(title).strip().rstrip(".…")
        #: Written as it is kept, a person's name of two words or any name of three is enough to be it anywhere.
        exact = len(name.split()) > (1 if source == "contacts" else 2) and name in text
        if source not in SOURCES or len(name) < (3 if exact and source == "contacts" else 8) or name.lower() not in low:
            continue
        if name.lower() not in notes and not set("[]|\n") & set(name):
            out.append((name, f"{SOURCES[source][1]}{ref_id}", exact))
    return out


def _line(text: str, at: int) -> int:
    """The start of the line `at` is on."""
    return text.rfind("\n", 0, at) + 1


def _spots(text: str, name: str, exact: bool, taken: list, lines: set[int]) -> list[tuple[int, int]]:
    """Where `name` first stands as a name on each line, clear of the spans in `taken` and of the `lines` that link it."""
    spots = []
    for match in re.finditer(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, re.I):
        start, end = match.span()
        if (line := _line(text, start)) in lines or any(start < b and a < end for a, b in taken):
            continue
        if exact or _named_anywhere(name) or (_BEFORE.search(text, max(0, start - 12), start) and _AFTER.match(text, end)):
            lines.add(line)
            spots.append((start, end))
    return spots


def link_names(session: Session, text: str) -> str:
    """`text` with each stored item's name made a link to it, once a line: a week told by day names a reminder under
    the day it was made and the day it was done, and both open it (owner, 2026-12-25)."""
    if not (text or "").strip():
        return text
    taken = [m.span() for m in _KEPT.finditer(text)]
    linked: dict[str, set[int]] = {}
    for m in _ADDRESS.finditer(text):
        linked.setdefault(m.group(1) + m.group(2), set()).add(_line(text, m.start()))
    found: list[tuple[int, int, str]] = []
    for name, address, exact in _candidates(session, text):
        spots = _spots(text, name, exact, taken, linked.setdefault(address, set()))
        taken += spots
        #: "@Ada Lovelace" is one link, not an "@" beside one.
        found += [(start - (text[max(0, start - 1) : start] == "@"), end, address) for start, end in spots]
    for start, end, address in sorted(found, reverse=True):
        text = f"{text[:start]}[{text[start:end]}]({address}){text[end:]}"
    return text


def item_rows(session: Session, text: str) -> list:
    """The Matching records rows of the items `text` links, in the order it names them."""
    keys = [
        (kind, source, int(ref_id))
        for prefix, ref_id in _ADDRESS.findall(text or "")
        for source, (kind, address) in (*SOURCES.items(), *_LISTED_ONLY.items())
        if address == prefix
    ]
    return chat_items._rows(session, keys)  # the index holds no binned or private item
