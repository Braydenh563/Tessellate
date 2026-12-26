"""Sync as log shipping: a segment out of one notebook, into another (WORLD_CLASS_PLAN B6).

The decisions are numbered in the plan; this module is decisions 1, 2, 3, 5,
7 and 8. In short: a segment is every note whose events in the audit log
fall after the receiver's cursor, each as its whole current state, so a
compacted run ships as the snapshot it already is. The receiver compares
each note's state with its own: the same is nothing to do, a difference is
settled by the later `updated_at`, and a text that loses is kept in the
note's History first. Each note's apply commits on its own and is a no-op
the second time, so a segment cut off part way is simply applied again;
the caller moves its cursor only after the last note (`sync_pull.pull`).

Private notes travel as the ciphertext in their column and land as it:
the key never leaves (decision 5). The folder, which carries no key, sends a
note made private after it went out in the clear as a `withheld` marker
instead (INBOX 1783), and one moved into a private space after it was shared goes as a `closed` marker over the home
network (L-general-3380): its name and when, no word of it and no space. The receiver deletes an untouched copy when
the note's author says so, and seals any other where it is (`sync_here.close`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from collections.abc import Callable
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any

from sqlalchemy import Text, func, select, type_coerce, update
from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, InterfaceError, ProgrammingError, StatementError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from tessellate.core import crypto, events, vault
from tessellate.core.database import Document, Entry, EntryRevision, impersonate_workspace
from tessellate.core.database_base import SealedWriteRefused
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import private_space  # its hook seals what lands in a private space here
from tessellate.entry import import_spaces, manager, manager_private, manager_purge, sync_facts, sync_here, sync_keys
from tessellate.entry.schemas import known_note_colour
from tessellate.entry.sync_facts import iso as _iso, utc as _utc, when as _when
from tessellate.entry.sync_here import KEY_PREFIX

logger = logging.getLogger("tessellate.sync")
FORMAT = 1
#: Notes per segment; a longer log answers `more` and is pulled in turns.
MAX_NOTES = 200
DAMAGED = "A sync segment arrived damaged or cut off; nothing from it was applied."
SAME_ID = ("This computer and the other one have the same sync id, so one notebook folder was copied from the other; "
           "nothing was synced. On one of them, press Make a new sync id in Settings, Import & export, "
           "Sync between computers, then sync again.")
#: What a malformed item raises on its way in, however it is shaped, and what the database says of a value it cannot
#: hold. A database that is locked, full or damaged is no fault of the item's.
_MALFORMED = (ValueError, TypeError, AttributeError, LookupError, OverflowError, StatementError)
_OF_A_VALUE = (DataError, IntegrityError, InterfaceError, ProgrammingError)
#: On the session while a segment sealed a note, so the file is scrubbed once after it.
_SEALED_ANY = "sync_sealed_a_note"
_FIELDS = {"sid": str, "content": str, "tags": list, "category": str, "space": str,
           "is_private": bool, "is_deleted": bool, "updated_at": str}
#: What a note may leave out, and is words when it does not.
_WORDS = ("deleted_at", "archived_at", "created_at", "edited_at", "privacy_at", "tags_sealed", "colour")
#: `<device>:<local id>` (`note_sid`, `sync_extras.Names.of`): letters, digits, `_` and `-` only. A sid becomes a file
#: name in a sync folder (folder_sync._blob_name), so one with a separator or `..` is refused with its list.
SID = re.compile(r"[A-Za-z0-9]{1,64}:[A-Za-z0-9_-]{1,64}")


#: The last SegmentError sentence, per thread: what a pull reports, never text read off the exception
#: (CodeQL, information exposure through an exception; the ai/skills.py pattern).
_LAST_PROBLEM = threading.local()


class SegmentError(ValueError):
    """A segment refused whole, before any write; the message is the Settings sentence."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        _LAST_PROBLEM.text = message


def last_problem() -> str:
    """The sentence of the last SegmentError raised on this thread."""
    return str(getattr(_LAST_PROBLEM, "text", "") or DAMAGED)


def sync_actor(device: str) -> str:
    """The audit actor of a change that came from `device`."""
    return f"sync:{device}"


def note_sid(entry: Entry, device: str) -> str:
    """A note's name across computers: `<device>:<id>` where it was written (decision 2)."""
    key = entry.client_key or ""
    return key[len(KEY_PREFIX):] if key.startswith(KEY_PREFIX) else f"{device}:{entry.id}"


def _sealed_tags(session: Session, entry: Entry) -> str:
    """A private note's tags as stored: a pass holds no key, so the column would answer that there are none."""
    raw = session.scalar(select(type_coerce(Entry.tags, Text)).where(Entry.id == entry.id)) or ""
    return raw if crypto.is_encrypted(raw) else ""


def note_state(session: Session, entry: Entry, device: str, mark: sync_facts.Marks | None = None) -> dict[str, Any]:
    """The whole note as a segment carries it: values, never a diff."""
    sid = note_sid(entry, device)
    mark = mark or sync_facts.marks(session, [entry.id])[entry.id]
    return {
        "sid": sid,
        "content": entry.content,
        "tags": events.tags_of(entry),
        "category": manager.category_name_for(session, entry),
        **import_spaces.sent(session, entry.workspace_id),
        "is_private": bool(entry.is_private),
        "is_deleted": bool(entry.is_deleted),
        "deleted_at": _iso(entry.deleted_at),
        "archived_at": _iso(entry.archived_at),
        "updated_at": _iso(entry.updated_at) or "",
        "pinned": bool(entry.pinned),
        "colour": entry.colour,
        **({"tags_sealed": _sealed_tags(session, entry)} if entry.is_private else {}),
        **sync_facts.state(entry, mark, sid.partition(":")[0] == device),
    }


def withheld(state: dict) -> dict[str, Any]:
    """A note made private where the reader holds no key: its name and times only, nothing of what it says."""
    return {"sid": state["sid"], "content": "", "tags": [], "category": "", "space": "default", "is_private": True,
            "is_deleted": False, "updated_at": state["updated_at"], "privacy_at": state.get("privacy_at"), "withheld": True}


def closed(session: Session, entry: Entry, device: str, mark: sync_facts.Marks) -> dict[str, Any]:
    """A note or board in a private space: its name and when it was shut away, nothing of what it says or where it is."""
    return _shut(note_sid(entry, device), sync_facts.switches(entry, mark)["privacy_at"] or "")


def _shut(sid: str, at: str) -> dict[str, Any]:
    return {**withheld({"sid": sid, "updated_at": at, "privacy_at": at}), "withheld": False, "closed": True}


#: A closed note for a version that knows no `closed`: made private at that time, with no words, and too old to win.
_LONG_AGO = "1970-01-01T00:00:00+00:00"


def _was_open(session: Session, entry_id: int, sid: str, since: int, peer: str) -> bool:
    """The computer that read this log up to `since` has the note in the clear: only it is told, for its older version
    would make an empty note of one it never had."""
    lines = list(session.execute(select(AuditLog.id, AuditLog.detail).where(
        AuditLog.entity_type == "entry", AuditLog.entity_id == entry_id, AuditLog.id <= since).order_by(AuditLog.id)))
    switches = [detail for _, detail in lines if (detail or "").startswith("private=")]
    return bool(lines or sid.partition(":")[0] == peer) and not (switches and switches[-1].startswith("private=True"))


def _given_up(session: Session, entry_id: int, device: str) -> dict | None:
    """A copy its author shut away, which left here for it: told on by name, unless it came back since."""
    line = sync_facts.passed_on(session, "entry", entry_id).get(entry_id)
    return _shut(line["sid"], line["at"]) if line and _find(session, device, line["sid"]) is None else None


def _sent(session: Session, entry_id: int, device: str, mark: sync_facts.Marks, to: tuple[int, str, int]) -> dict | None:
    """The note as the reader `to` (its cursor, its name, what it reads) gets it, or None for one that stays home."""
    entry = session.get(Entry, entry_id)
    if entry is None:
        told = _given_up(session, entry_id, device)
        return _shut_for(session, entry_id, told, to) if told else None
    if entry.is_board:
        return None
    if not private_space.stays_home(entry, private_space.private_space_ids(session)):
        return note_state(session, entry, device, mark)
    return _shut_for(session, entry_id, closed(session, entry, device, mark), to)


def _shut_for(session: Session, entry_id: int, told: dict, to: tuple[int, str, int]) -> dict | None:
    """The closing `told` as this reader takes it."""
    since, peer, reads = to
    if reads >= 3:
        return told
    if not _was_open(session, entry_id, told["sid"], since, peer):
        return None
    return {k: v for k, v in told.items() if k not in ("closed", "withheld")} | {"updated_at": _LONG_AGO}


def digest(notes: list) -> str:
    return hashlib.sha256(json.dumps(notes, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _changed(session: Session, since: int, top: int, peer: str) -> list[tuple[int, int]]:
    """(note id, its last event id) for notes changed after `since`, oldest first;
    a change `peer` itself caused is not echoed back to it."""
    last = func.max(AuditLog.id)
    return list(session.execute(
        select(AuditLog.entity_id, last)
        .where(AuditLog.entity_type == "entry", AuditLog.entity_id.is_not(None),
               AuditLog.id > since, AuditLog.id <= top, AuditLog.actor != sync_actor(peer))
        .group_by(AuditLog.entity_id).order_by(last).limit(MAX_NOTES + 1)
    ).all())


def _not_its_own_deletes(session: Session, rows: list[tuple[int, int]], peer: str) -> list[tuple[int, int]]:
    """Without the notes deleted here only because `peer` said so: its backup, put back since, holds them again."""
    actors = dict(session.execute(select(AuditLog.id, AuditLog.actor).where(AuditLog.id.in_([at for _, at in rows]))).all())
    here = set(session.scalars(select(Entry.id).where(Entry.id.in_([i for i, _ in rows]), Entry.deleted_at.is_(None))))
    return [(i, at) for i, at in rows if i in here or actors[at] != sync_actor(peer)]


def export_segment(session: Session, device: str, since: int, peer: str, reads: int = 2,  # noqa: PLR0913
                   whole: bool = False) -> dict[str, Any]:
    """Every note changed after `since` in this notebook's log, for `peer`, whose version reads what `reads` carries.
    `whole`: what came from `peer` too, for one that put a backup back and lost it."""
    top = session.scalar(select(func.max(AuditLog.id))) or 0
    with impersonate_workspace(session, ""):  # every space: no request's view applies here
        rows = _changed(session, max(since, 0), top, "" if whole else peer)
        more = len(rows) > MAX_NOTES
        rows = rows[:MAX_NOTES]
        last = rows[-1][1] if rows else since
        if whole:
            rows = _not_its_own_deletes(session, rows, peer)
        log = sync_facts.marks(session, [i for i, _ in rows])
        told = [_sent(session, i, device, log[i], (since, peer, reads)) for i, _ in rows]
        notes = [note for note in told if note is not None]
    upto = last if more else max(top, since)
    return {"format": FORMAT, "carries": sync_facts.CARRIES, "device": device, "since": since, "upto": upto, "more": more,
            "notes": notes, "digest": digest(notes)}


def _valid_note(item: object) -> bool:
    if not isinstance(item, dict) or not all(isinstance(item.get(k), t) for k, t in _FIELDS.items()):
        return False
    if not all(isinstance(item.get(k), str | None) for k in _WORDS) or "plain" in item:  # `plain` is `sync_keys.opened`'s
        return False
    return (SID.fullmatch(item["sid"]) is not None and sync_facts.storable(item) and _when(item["updated_at"]) is not None
            and isinstance(item.get("sources_sealed", {}), dict) and all(isinstance(x, str) for x in item["tags"]) and isinstance(item.get("opened_after", []), list))


def check(segment: object, me: str, folder: bool = False) -> list[dict]:
    """The segment's notes, or SegmentError before anything is written (decision 8). A `withheld` marker is the
    folder's alone (it carries no key); over the home network one is refused.

    A segment that came whole with a note in it that is not in order is not refused: it would be the same at the next
    sync, and nothing after it would ever arrive. That note is left out (`apply_segment` counts it)."""
    if not isinstance(segment, dict) or segment.get("format") != FORMAT:
        raise SegmentError(DAMAGED)
    notes, upto = segment.get("notes"), segment.get("upto")
    if not isinstance(notes, list) or type(upto) is not int or segment.get("digest") != digest(notes):
        raise SegmentError(DAMAGED)
    if segment.get("device") == me or not isinstance(segment.get("device"), str):
        raise SegmentError("That segment came from this computer; nothing was applied.")
    if not folder and any(isinstance(item, dict) and item.get("withheld") for item in notes):
        raise SegmentError(DAMAGED)
    return [item for item in notes if _valid_note(item)]


def _locked(error: Exception) -> bool:
    """This notebook was locked while the item was on its way in: it waits for the key, and nothing is wrong with it."""
    return isinstance(getattr(error, "orig", None) or error, (SealedWriteRefused, private_space.VaultLocked))


def commit_one(session: Session, work: Callable[[], str], report: dict[str, int]) -> str:
    """One item, committed by itself; its outcome. A malformed one is left out and counted: refusing the pull for it
    would stop this computer syncing for as long as the other one has it."""
    try:
        outcome = work()
        session.commit()
    except (*_MALFORMED, private_space.VaultLocked) as error:
        if isinstance(error, DBAPIError) and not isinstance(error, _OF_A_VALUE):
            raise
        session.rollback()
        outcome = "waiting" if _locked(error) else "damaged"
        if outcome == "damaged":
            logger.exception("sync: an item from the other computer could not be read")
    report[outcome] += 1
    return outcome


def _find(session: Session, me: str, sid: str) -> Entry | None:
    if (local := sync_facts.own_id(sid, me)) is not None:
        own = session.get(Entry, local)
        if own is not None and not (own.client_key or "").startswith(KEY_PREFIX):
            return own  # else one of this computer's own that came back from another after a backup was put back
    return session.scalars(select(Entry).where(Entry.client_key == KEY_PREFIX + sid)).first()


def _colour(value: Any) -> str | None:
    """The other device's note colour under the rule a save here follows; one this app cannot draw is no colour."""
    try:
        return known_note_colour(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _set_state(session: Session, entry: Entry, item: dict) -> None:
    """Write the whole state; ciphertext stays ciphertext, sealed with this key when `sync_keys.opened` could."""
    entry.is_private = item["is_private"]  # first: the category's read flushes, and only a private row's tags are sealed
    entry.content = item["content"]
    entry.tags = json.dumps(item["tags"])
    entry.category_id = manager.get_or_create_category(session, item["category"], workspace_id=entry.workspace_id).id
    entry.is_deleted = item["is_deleted"]
    entry.deleted_at = _when(item.get("deleted_at"))
    entry.archived_at = _when(item.get("archived_at"))
    entry.pinned = bool(item.get("pinned"))
    entry.colour = _colour(item.get("colour"))
    session.flush()
    if not entry.is_private:
        manager.record_dates(session, entry)
        manager.reindex_properties(session, entry)
    # Last, after anything above that touched the row: the sender's time, not
    # this computer's, so the next comparison of the two is like with like.
    _hold_time(session, entry, _when(item["updated_at"]))


def _create(session: Session, item: dict) -> None:
    # Private from its first write: where it came from is sealed as it is set, never put down in the clear first.
    entry = Entry(content="", client_key=KEY_PREFIX + item["sid"], workspace_id=import_spaces.land(session, item),
                  is_private=item["is_private"])
    session.add(entry)
    sync_facts.fill(entry, item, theirs=True, untouched=True)
    session.flush()
    edited = entry.edited_at
    _set_state(session, entry, item)
    entry.edited_at = edited
    _hold_time(session, entry, _when(item["updated_at"]))
    manager.log_action(session, "created", "entry", entry.id, "from the other computer",
                       payload={"after": events.entry_state(entry)})
    if _when(item.get("privacy_at")):  # when it was made private or readable, for the computers this one syncs with
        manager.log_action(session, "edited", "entry", entry.id, sync_facts.switched(item["is_private"], item["privacy_at"]))


def _theirs_win(entry: Entry, item: dict, me: str, peer: str) -> bool:
    """The later `updated_at` wins the whole note; on a tie, the larger device id (decision 3)."""
    mine, theirs = _utc(entry.updated_at), _when(item["updated_at"])
    return theirs > mine or (theirs == mine and peer > me)


def _plain(content: str, key: bytes | None) -> str | None:
    """The words, or None for a sealed text `key` does not open."""
    if not crypto.is_encrypted(content):
        return content
    try:
        return crypto.decrypt(key, content) if key is not None else None
    except crypto.DecryptionError:
        return None


def _kept_already(session: Session, entry: Entry, item: dict, key: bytes | None) -> bool:
    """The other computer's text is in this note's History (the same segment read twice, or this copy's own past)."""
    words = item.get("plain") or item["content"]
    held = session.scalars(select(EntryRevision.content).where(EntryRevision.entry_id == entry.id))
    return any(content == words or _plain(content, key) == words for content in held)


def _keep_theirs_as_version(session: Session, entry: Entry, item: dict, key: bytes | None) -> bool:
    """The other computer's text, kept in this note's History rather than lost, sealed when the note is private.
    False when History has it already."""
    if _kept_already(session, entry, item, key):
        return False
    content = item["content"]
    if entry.is_private and not crypto.is_encrypted(content):
        content = crypto.encrypt(key, content)  # `_must_wait` let no plain text past without the key
    session.add(EntryRevision(entry_id=entry.id, content=content, tags=json.dumps(item["tags"])))
    manager.log_action(session, "revised", "entry", entry.id, "the other computer's version")
    return True


def _purge_copy(session: Session, entry: Entry, uploads: Path | None, item: dict) -> str:
    manager_purge.seal_private_events(session, [entry.id])
    manager_purge.purge_entries(session, [entry], uploads_dir=uploads, whole=True, said=sync_facts.given_up(item))
    mark_sealed(session)
    return "applied"


def close_copy(session: Session, me: str, peer: str, item: dict, uploads: Path | None, folder: bool = False,  # noqa: PLR0913
               changed: bool = False) -> str:
    """A note or board made private, or shut in a private space, on the other computer after it came here in the clear
    (INBOX 1783, L-general-3380), as `sync_here.close` has it. `changed`: it says something it did not at the last sync."""
    entry = _find(session, me, item["sid"])
    if entry is None:
        return "same"

    def take_back() -> bool:
        return item["sid"].partition(":")[0] == peer and not changed and not sync_here.changed(session, "entry", entry.id, uploads)

    verdict = sync_here.close(session, entry, item, take_back, folder)
    if verdict == "purge":
        return _purge_copy(session, entry, uploads, item)
    if verdict != "seal":
        return verdict
    was = entry.updated_at
    if not manager_private.set_private(session, entry, True, at=sync_facts.closing(item)):
        return "waiting"  # locked since `sync_here.close` looked
    mark_sealed(session)
    _hold_time(session, entry, was)
    return "applied"


def mark_sealed(session: Session, sealed: bool = True) -> None:
    session.info[_SEALED_ANY] = session.info.get(_SEALED_ANY, False) or sealed


def scrub_sealed(session: Session) -> None:
    """Once after a pull that sealed or took back anything: its words go from the search tables and the file's free
    pages too (SEC-03). Before SQLite 3.46.1 a deleted row's words stay in those tables till they are merged."""
    if session.info.pop(_SEALED_ANY, False):
        manager_private.scrub_private_leftovers(session)


class _Match:
    """One note's two copies side by side: what differs, and whose stands (decision 3).

    The words go to the later `updated_at`; private or not goes to the later switch (`sync_facts.privacy`), so a
    note made private here is never opened by an older plain copy, and that alone is no conflict (audit c3)."""

    def __init__(self, session: Session, entry: Entry, item: dict, who: tuple[str, str, bytes | None]) -> None:
        me, peer, self.key = who
        self.entry, self.item = entry, item
        self.mark = mark = sync_facts.marks(session, [entry.id])[entry.id]
        self.mine = note_state(session, entry, me, mark)
        self.untouched = item["sid"].partition(":")[0] != me and not mark.touched
        self.private, self.since = (True, None) if private_space.held_shut(session, entry) else sync_facts.privacy(self.mine, item)
        unread = crypto.is_encrypted(item["content"]) and "plain" not in item
        self.win = _theirs_win(entry, item, me, peer) and (self.private or not unread)  # never ciphertext as its words
        self.later = _when(item["updated_at"]) > _utc(entry.updated_at)
        self.words = self._words_differ()

    def _words_differ(self) -> bool:
        if self.mine["content"] == self.item["content"]:
            return False
        here = _plain(self.mine["content"], self.key)
        there = self.item["plain"] if "plain" in self.item else _plain(self.item["content"], None)
        if here is not None and there is not None:
            return here != there
        # Sealed under a key this computer lacks: only the times can tell, and an equal time is the same note.
        return _when(self.item["updated_at"]) != _utc(self.entry.updated_at)

    def _tags(self) -> list[str]:
        """The other copy's tags; this one's when a private note's could not be read (or an older version left them out)."""
        item = self.item
        known = not item["is_private"] or ("plain" in item and ("tags_sealed" in item or item["tags"]))
        return item["tags"] if known else self.mine["tags"]

    def filing_differs(self) -> bool:
        def of(state: dict, tags: list[str]) -> tuple:
            return (tags, state["category"], state["is_deleted"], bool(state.get("archived_at")),
                    bool(state.get("pinned")), state.get("colour"))

        return of(self.mine, self.mine["tags"]) != of(self.item, self._tags())

    def must_wait(self) -> bool:
        """Something to seal or open, or two sealed texts to compare, and this notebook is locked."""
        if self.key is not None or not (self.mine["is_private"] or self.item["is_private"]):
            return False
        return self.mine["is_private"] != self.item["is_private"] or self.words

    def refused(self) -> bool:
        """Open there by someone who had not seen it made private here, so it stays private, and that computer, which
        read of the closing while its own copy was private, has to hear of it again (`sync_facts.privacy`)."""
        return bool(self.entry.is_private) and not self.item["is_private"] and not sync_facts.knew(self.item, self.mine.get("privacy_at"))

    def fill(self, session: Session) -> None:
        if sync_facts.fill(self.entry, self.item, self.win and self.later, self.untouched):
            _hold_time(session, self.entry, _when(self.mine["updated_at"]))

    def switch(self, session: Session) -> bool:
        """Private or readable as the later switch says, with everything `set_private` does for either."""
        if self.private == bool(self.entry.is_private):
            return False
        private_space.switch(session, self.entry, self.private, self.since or "")  # raises when locked since: it waits
        mark_sealed(session, self.private)
        _hold_time(session, self.entry, _when(self.mine["updated_at"]))
        return True

    def take(self, session: Session) -> None:
        """The other computer's whole note, this one's words kept in History first when they differ: sealed there if
        the note was private or becomes it, so the switch goes before or after."""
        entry = self.entry
        if self.private:
            self.switch(session)
        if self.words:
            manager.record_revision(session, entry)
        self.switch(session)
        was, edited = events.entry_state(entry), entry.edited_at
        _set_state(session, entry, {**self.item, "content": self._content(), "tags": self._tags(),
                                    "is_private": self.private})
        entry.edited_at = edited if "edited_at" in self.item else entry.edited_at
        _hold_time(session, entry, _when(self.item["updated_at"]))
        manager.log_action(session, "edited", "entry", entry.id, "from the other computer",
                           payload=events.changed(was, events.entry_state(entry)))

    def _content(self) -> str:
        """The words to store, in the form the note's privacy asks for."""
        if not self.words:
            return self.entry.content
        content = self.item["content"]
        if self.private and not crypto.is_encrypted(content):
            return crypto.encrypt(self.key, content)
        return content if self.private else self.item.get("plain", content)


def _hold_time(session: Session, entry: Entry | Document, value: datetime | None) -> None:
    """The note's time as the sync says, not the moment it was applied. Written by itself after everything else:
    set together with a change to the row, a time equal to the one held is left out and the column's `onupdate`
    moves it."""
    session.flush()
    table = entry.__table__
    session.execute(update(table).where(table.c.id == entry.id).values(updated_at=value))
    set_committed_value(entry, "updated_at", value)


def _apply_one(session: Session, me: str, peer: str, item: dict, both: sync_keys.Keys | None = None) -> str:
    entry = _find(session, me, item["sid"])
    key = both[1] if both else vault.key()
    if entry is None:
        if (item["is_private"] and key is None) or import_spaces.closed(session, item):
            return "waiting"  # taken now it would stay sealed under the other computer's key, or not be sealed at all
        _create(session, item)
        return "applied"
    match = _Match(session, entry, item, (me, peer, key))
    if match.must_wait():
        return "waiting"
    if match.refused():
        with events.acting_as("system:sync"):  # said again, above what the other computer has read of this log
            manager.log_action(session, "dated", "entry", entry.id)
    match.fill(session)
    if match.win and (match.words or match.filing_differs()):
        match.take(session)
        return "applied"
    switched = match.switch(session)
    if match.words and _keep_theirs_as_version(session, entry, item, key):
        return "conflicts"
    return "applied" if switched else "same"


def apply_segment(session: Session, me: str, segment: dict, both: sync_keys.Keys | None = None,
                  uploads: Path | None = None, folder: bool = False, again: bool = False) -> dict[str, int]:  # noqa: PLR0913
    """Apply a checked segment, one committed note at a time; counts by outcome, `damaged` for one left out.
    `again`: a backup was put back here, so a note of this computer's own that is missing comes back, unless the log
    says it was deleted.

    `both` (the other computer's data key and this one's) reseals its private notes here; `uploads` is where a
    withdrawn note's files are deleted from.
    A withheld marker counts only from the folder."""
    notes = check(segment, me, folder)
    peer = segment["device"]
    report = {"applied": 0, "same": 0, "conflicts": 0, "waiting": 0, "damaged": len(segment["notes"]) - len(notes)}
    ended = {f"{me}:{i}" for i in sync_facts.gone_here(session, "entry")} if again else set()
    with events.acting_as(sync_actor(peer)), impersonate_workspace(session, ""):
        def one(item: dict) -> str:
            if item["sid"] in ended and _find(session, me, item["sid"]) is None:
                return "same"
            if item.get("closed") is True or item.get("withheld") is True:
                return close_copy(session, me, peer, item, uploads, folder=item.get("closed") is not True)
            return _apply_one(session, me, peer, sync_keys.opened(item, both), both)

        for item in notes:
            commit_one(session, partial(one, item), report)
    scrub_sealed(session)
    return report
