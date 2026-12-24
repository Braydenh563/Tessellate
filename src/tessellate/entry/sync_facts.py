"""What a synced note is besides its words (audit c3, 2026-12-22): the day it was made and edited, where it came
from, whether it is a draft, and when it was last made private or readable.

Before this a note arrived made on the day it arrived, a web clip arrived as the person's own words (so the guard
on untrusted text, `manager.came_from_outside`, no longer knew it) and a draft arrived finished. A segment that
carries these says so (`CARRIES`); one from an older version does not, and nothing here is touched by it. A
notebook synced before then pulls once more from the start to get them (`sync_pull._again_from_the_start`).

Two rules keep a copy that lost a fact from taking it off the one that still has it: a day made only ever moves
earlier, and a flag that is off is sent only by the computer that wrote the note or changed it.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, NamedTuple

from sqlalchemy import Text, case, func, select, type_coerce
from sqlalchemy.orm import Session, object_session

from tessellate.core import clock, crypto, event_words, events
from tessellate.core.database import Entry, EntryLink
from tessellate.core.database_models_more import AuditLog

#: What a segment carries: 1 was the words and the filing, 2 is these facts too, 3 says of a shared note that it is in
#: a private space now (`sync_segments.closed`). The reader says which it reads; one that says nothing reads 2 at most.
CARRIES = 3
#: `set_private`'s log line; a switch that came by sync adds " at <when it was made there>".
_SWITCH = event_words.SWITCH
#: The switch of a note or document that was private already when a private space took it.
SHUT_AWAY = f"{_SWITCH}True in a private space"
_SOURCES = {"source_url": 2000, "source_title": 300, "source_path": 500}
#: Sealed at rest with a private note.
SEALED_SOURCES = ("source_url", "source_title")
_FLAGS = ("is_draft", "user_filed", "pinned_context")


def utc(value: datetime) -> datetime:
    return clock.aware_utc(value)


def iso(value: datetime | None) -> str | None:
    return utc(value).isoformat() if value else None


def when(text: object) -> datetime | None:
    try:
        return utc(datetime.fromisoformat(text)) if isinstance(text, str) and text else None
    except (ValueError, OverflowError):  # the second: a year so far off that UTC has none
        return None


#: How many closings of one item are named to the other computer: the newest, more than anyone makes by hand.
_CLOSINGS = 50


class Marks(NamedTuple):
    """What the log says of one note: when its privacy last changed, whether anyone here ever changed it, and each time
    it was made private that this notebook knows of, here or on another computer."""

    privacy_at: datetime | None = None
    touched: bool = False
    shut: tuple[datetime, ...] = ()
    #: It was private from the start: the first line of all says it was made readable.
    born_shut: bool = False
    #: The last line of all says it was made private.
    last_shut: bool = False


def _switched_at(detail: str, logged: datetime) -> datetime:
    """The time in the line for a switch that came by sync, else the line's own."""
    return when(detail.partition(" at ")[2]) or utc(logged)


def marks(session: Session, ids: list[int], kind: str = "entry") -> dict[int, Marks]:
    """`Marks` for each note (a board is one) or document in `ids`, in two reads."""
    of_note = (AuditLog.entity_type == kind, AuditLog.entity_id.in_(ids))
    by_person = case((AuditLog.actor.not_like("sync:%") & AuditLog.actor.not_like("system:%")
                      & AuditLog.action.not_in(events.QUIET_ACTIONS), 1), else_=0)
    touched = dict(session.execute(select(AuditLog.entity_id, func.max(by_person)).where(*of_note)
                                   .group_by(AuditLog.entity_id)).all())
    lines: dict[int, list[tuple[bool, datetime]]] = {}
    for i, detail, at in session.execute(select(AuditLog.entity_id, AuditLog.detail, AuditLog.created_at).where(
            *of_note, AuditLog.detail.startswith(_SWITCH, autoescape=True)).order_by(AuditLog.id)):
        lines.setdefault(i, []).append((detail.startswith(f"{_SWITCH}True"), _switched_at(detail, at)))
    return {i: _marks(lines.get(i, []), bool(touched.get(i))) for i in ids}


def _marks(lines: list[tuple[bool, datetime]], touched: bool) -> Marks:
    if not lines:
        return Marks(None, touched)
    return Marks(lines[-1][1], touched, tuple(at for private, at in lines if private), not lines[0][0], lines[-1][0])


def last_switch(session: Session, kind: str, row_id: int) -> str:
    """The item's newest line of being made private or readable, or ""."""
    return session.scalar(select(AuditLog.detail).where(
        AuditLog.entity_type == kind, AuditLog.entity_id == row_id, AuditLog.detail.startswith(_SWITCH, autoescape=True))
        .order_by(AuditLog.id.desc()).limit(1)) or ""


def switches(row: Any, mark: Marks) -> dict[str, Any]:
    """When the item was last made private or readable; and of a readable one, each time it was made private that this
    notebook knew of when it was opened, by which another copy's closing is told from one nobody here had heard of.
    A private one with no such line goes by the day it was made; one the log last says was opened (a document made
    private before the log kept that line) by its last change, which is no earlier."""
    if row.is_private:
        return {"privacy_at": iso(mark.privacy_at) if mark.last_shut else iso(row.updated_at if mark.privacy_at else row.created_at)}
    known = [iso(at) for at in mark.shut[-_CLOSINGS:]] + ([iso(row.created_at)] if mark.born_shut else [])
    return {"privacy_at": iso(mark.privacy_at), **({"opened_after": known} if known else {})}


def state(entry: Entry, mark: Marks, own: bool) -> dict[str, Any]:
    """The facts as a segment carries them. `own`: written on this computer."""
    flags = {name: bool(getattr(entry, name)) for name in _FLAGS}
    return {
        "created_at": iso(entry.created_at),
        "edited_at": iso(entry.edited_at),
        **switches(entry, mark),
        **_sources(entry),
        **{name: on for name, on in flags.items() if on or own or mark.touched},
    }


def _sources(entry: Entry) -> dict[str, Any]:
    """Where the note came from. Of a private one the address and title go as stored, sealed, in a field of their own
    (`sync_keys.opened` reads it): with the key held the columns answer in the clear, and without it they are empty."""
    said = {name: getattr(entry, name) or "" for name in _SOURCES}
    if not entry.is_private:
        return said
    raw = object_session(entry).execute(select(*(type_coerce(getattr(Entry, name), Text).label(name) for name in SEALED_SOURCES))
                                        .where(Entry.id == entry.id)).one()
    kept = {name: text for name, text in raw._mapping.items() if text and crypto.is_encrypted(text)}
    return {**said, **dict.fromkeys(SEALED_SOURCES, ""), "sources_sealed": kept}


def fill(entry: Entry, item: dict, theirs: bool, untouched: bool) -> bool:
    """The other computer's facts into this copy; True when any changed.

    `theirs`: its whole note won. `untouched`: the note came from elsewhere and nobody here changed it, so a flag
    that is on there was lost on the way, whatever the times say (opening a note used to move its time)."""
    was = _held(entry)
    made = when(item.get("created_at"))
    if made is not None and (entry.created_at is None or made < utc(entry.created_at)):
        entry.created_at = made
    _fill_sources(entry, item, theirs)
    for name in _FLAGS:
        if isinstance(item.get(name), bool) and (theirs or (untouched and item[name])):
            setattr(entry, name, item[name])
    if "edited_at" in item and (theirs or untouched):
        entry.edited_at = when(item["edited_at"]) or (None if theirs else entry.edited_at)
    return _held(entry) != was


def _fill_sources(entry: Entry, item: dict, theirs: bool) -> None:
    for name, longest in _SOURCES.items():
        text = item.get(name)
        if isinstance(text, str) and text and (theirs or not getattr(entry, name)):
            setattr(entry, name, text[:longest])


def _held(entry: Entry) -> tuple:
    return (iso(entry.created_at), iso(entry.edited_at), *(getattr(entry, n) or "" for n in _SOURCES),
            *(bool(getattr(entry, n)) for n in _FLAGS))


def gone_here(session: Session, kind: str) -> set[int]:
    """The ids of notes (`entry`), documents or rows this notebook's log says were deleted. One still here may be in it."""
    kinds = (kind, "recycle_bin") if kind == "entry" else (kind,)
    out: set[int] = set()
    for i, payload in session.execute(select(AuditLog.entity_id, AuditLog.payload).where(
            AuditLog.entity_type.in_(kinds), AuditLog.action.in_(("deleted", "purged")))):
        ids = payload.get("ids") if isinstance(payload, dict) else None
        out.update(ids if isinstance(ids, list) else [i] if i is not None else [])
    return out


def given_up(item: dict) -> dict[str, dict[str, str]]:
    """What the log keeps of a copy that left because its author shut it away: the name and when, nothing it said."""
    return {"closed": {"sid": item["sid"], "at": closing(item)}}


def passed_on(session: Session, kind: str, only: int | None = None) -> dict[int, dict[str, str]]:
    """The copies given up here (`given_up`), by the id each had. A third computer that has its copy from this one hears
    of the closing from nobody else (L-general-5500)."""
    lines = select(AuditLog.entity_id, AuditLog.payload).where(
        AuditLog.entity_type == kind, AuditLog.action == "purged", AuditLog.entity_id.is_not(None), AuditLog.actor.like("sync:%"))
    told = session.execute(lines if only is None else lines.where(AuditLog.entity_id == only)).all()
    return {i: payload["closed"] for i, payload in told if isinstance(payload, dict) and isinstance(payload.get("closed"), dict)}


def own_id(sid: str, device: str) -> int | None:
    """The local id in a name this computer gave, or None: a sid comes from outside, and not every digit is a number
    (`"\u00b2".isdigit()`), nor every number one the database can hold."""
    maker, _, number = sid.partition(":")
    return int(number) if maker == device and number.isascii() and number.isdigit() and len(number) < 19 else None


def storable(value: object) -> bool:
    """Whether what came from outside can be written at all: half a character (a lone surrogate) stops the database."""
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        return False
    return True


def switched(private: bool, at: str | None = None) -> str:
    """The log line `marks` reads: made private or readable, `at` when that was on another computer."""
    return f"{_SWITCH}{private}" + (f" at {at}" if at else "")


def knew(opened: dict, closing: str | None) -> bool:
    """The readable copy `opened` was made readable by someone who knew of this closing."""
    at, known = when(closing), opened.get("opened_after")
    return at is not None and isinstance(known, list) and at in {when(x) for x in known}


def privacy(mine: dict, item: dict) -> tuple[bool, str | None]:
    """(private, since when) for the two copies. Made private stands, until it is made readable by someone who knew of
    it: clocks are never compared, for one that is hours ahead would keep a copy readable for good (review, 2026-12-22).

    One rule for a note, a board and a document (2026-12-23): a copy its own person closed there is opened only by a
    person who had seen that closing. Seen is a closing that was made here or that sealed the copy here; the log has a
    line for those alone. A copy that was private already when the other's closing came shows its person nothing new,
    so nothing is written down, or it would hang on who synced first. Opened then, it is sealed once more by the
    closing nobody here had seen, and opened after that it is open on both.
    What that costs is a note sealed that was meant to be open, which loses nothing and is undone by hand."""
    if mine["is_private"] == item["is_private"]:
        times = [t for t in (mine.get("privacy_at"), item.get("privacy_at")) if when(t)]
        return mine["is_private"], max(times, key=when) if times else None
    shut, opened = (mine, item) if mine["is_private"] else (item, mine)
    if knew(opened, shut.get("privacy_at")):
        return False, opened.get("privacy_at")
    return True, shut.get("privacy_at")


def closing(item: dict) -> str:
    """When an item that is private there now was made so; an older version's folder marker says its last change."""
    return item["privacy_at"] if when(item.get("privacy_at")) else item.get("updated_at") or ""


# --- what the log says of links --------------------------------------------------

Pair = tuple[int, int]
#: `-> entry 12`, then a reason in brackets, or ` at <when>` for a change that came by sync.
_LINK_LINE = re.compile(r"-> entry (\d+)(?: at (\S+))?")
_LINK_ACTIONS = ("linked", "relinked", "unlinked")
#: One line for many links: the audit that rewrote their reasons, and the undo that put them back
#: (`ai.links`). Its payload names them; the ends are read off the links that are still here.
_BATCH_ACTIONS = ("audited", "restored")


class LinkLine(NamedTuple):
    """The newest thing the log says of a pair of notes."""

    at: datetime
    gone: bool
    by_sync: bool


def pair(one: int, other: int) -> Pair:
    return (one, other) if one < other else (other, one)


def said_of_links(session: Session, about: int | None = None) -> dict[Pair, LinkLine]:
    """The newest line about each pair, or about the pairs of one note."""
    one, many = AuditLog.action.in_(_LINK_ACTIONS), AuditLog.action.in_(_BATCH_ACTIONS) & AuditLog.entity_id.is_(None)
    if about is not None:
        one &= (AuditLog.entity_id == about) | AuditLog.detail.startswith(f"-> entry {about}", autoescape=True)
    out: dict[Pair, LinkLine] = {}
    for row in session.execute(select(AuditLog.entity_id, AuditLog.detail, AuditLog.action, AuditLog.created_at, AuditLog.actor,
                                      AuditLog.payload).where(AuditLog.entity_type == "entry", one | many).order_by(AuditLog.id)):
        found = _LINK_LINE.match(row.detail or "")
        pairs = _batch_pairs(session, row.payload) if row.entity_id is None else [
            pair(row.entity_id, int(found[1]))] if found else []
        line = LinkLine((found and when(found[2])) or utc(row.created_at), row.action == "unlinked",
                        (row.actor or "").startswith("sync:"))
        out.update(dict.fromkeys(pairs, line))
    return out


def _batch_pairs(session: Session, payload: object) -> list[Pair]:
    links = payload.get("links") if isinstance(payload, dict) else None
    ids = [x["id"] for x in links or [] if isinstance(x, dict) and isinstance(x.get("id"), int)]
    return [pair(*ends) for start in range(0, len(ids), 500) for ends in session.execute(
        select(EntryLink.source_entry_id, EntryLink.target_entry_id).where(EntryLink.id.in_(ids[start:start + 500])))]


def made_here(session: Session, entry_id: int) -> bool:
    """A link on this note that a person or Atlas made or changed here, not one that came with the note."""
    ends = {pair(*row) for row in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id).where(
        (EntryLink.source_entry_id == entry_id) | (EntryLink.target_entry_id == entry_id)))}
    said = said_of_links(session, entry_id) if ends else {}
    return any(e not in said or not said[e].by_sync for e in ends)
