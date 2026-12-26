"""The links between notes, and which note answers which, between paired computers (audit c3, 2026-12-22).

Before this a sync left every link behind (121 on one computer, none on the other). They travel beside the
documents' manifest as one list, read after the notes are in, because both ends have to be here first:

- a link is named by its two notes' sids, in either order (the app keeps one link for a pair);
- its time is the newest line about the pair in the activity log (`linked`, `relinked`, `unlinked`), or the
  day it was made when there is none. The later time wins the whole link, so a reason changed on either
  computer reaches the other, and a pull run twice, or cut off part way, ends the same;
- a link is taken away only by a line that says it was. Missing from the list is never enough: a notebook put
  back from an older backup, or a private note that stayed home, must not remove a link here;
- a reply gets its parent when it has none here.

A link on a private note travels to a paired computer with its reason and properties as stored, ciphertext
(a pass holds no key), and is opened and sealed again here as the note is (`sync_keys`). Without both keys it
waits: the list is read whole at every sync, so the next one after the unlock takes it. The folder carries no
such link at all.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Iterable

from sqlalchemy import Text, select, type_coerce, update
from sqlalchemy.orm import Session

from tessellate.core import crypto, vault
from tessellate.core.database import (
    LINK_TYPES,
    Entry,
    EntryLink,
    RelationType,
    impersonate_workspace,
)
from tessellate.entry import manager, manager_links, private_space
from tessellate.entry.sync_facts import Pair, iso, said_of_links, storable, utc, when
from tessellate.entry.sync_facts import pair as _pair
from tessellate.entry.sync_keys import Keys
from tessellate.entry.sync_segments import DAMAGED, KEY_PREFIX, SegmentError, digest
from tessellate.repo import Conflict, Invalid, relation_types

FORMAT = 1
#: Links per commit: a pull cut off part way keeps what it had.
BATCH = 200


class _Notes:
    """Every note that may be named to another computer, by id and by sid."""

    def __init__(self, session: Session, device: str) -> None:
        rows = session.execute(select(Entry.id, Entry.client_key, Entry.is_private, Entry.parent_id, Entry.workspace_id)
                               .where(Entry.sealed_by_space.is_(False),
                                      Entry.workspace_id.not_in(private_space.private_space_ids(session)))).all()
        self.sid = {i: key[len(KEY_PREFIX):] if (key or "").startswith(KEY_PREFIX) else f"{device}:{i}"
                    for i, key, *_ in rows}
        self.local = {sid: i for i, sid in self.sid.items()}
        self.private = {i for i, _, private, *_ in rows if private}
        self.parent = {i: parent for i, _, _, parent, _ in rows if parent is not None}
        self.space = {i: space or "default" for i, *_, space in rows}


class _Here:
    """This notebook's links as they stand: each pair's row and time, and the pairs whose link was taken away."""

    def __init__(self, session: Session, notes: _Notes) -> None:
        said = said_of_links(session)
        self.rows: dict[Pair, Any] = {}
        self.at: dict[Pair, datetime] = {}
        for row in session.execute(select(
                EntryLink.id, EntryLink.source_entry_id, EntryLink.target_entry_id, EntryLink.created_at,
                type_coerce(EntryLink.reason, Text).label("reason"), type_coerce(EntryLink.props, Text).label("props"),
                EntryLink.reason_confidence, EntryLink.link_type, EntryLink.origin, EntryLink.two_way)
                .order_by(EntryLink.id)):
            pair = _pair(row.source_entry_id, row.target_entry_id)
            if pair in self.rows or pair[0] not in notes.sid or pair[1] not in notes.sid:
                continue
            line, made = said.get(pair), utc(row.created_at)
            self.rows[pair], self.at[pair] = row, made if line is None or line.gone else max(made, line.at)
        self.gone = {pair: line.at for pair, line in said.items()
                     if line.gone and pair not in self.rows and pair[0] in notes.sid and pair[1] in notes.sid}
        self.at.update(self.gone)


def _shown(row: Any, notes: _Notes, at: datetime) -> dict[str, Any]:
    return {"from": notes.sid[row.source_entry_id], "to": notes.sid[row.target_entry_id], "at": iso(at),
            "created_at": iso(row.created_at), "reason": row.reason, "confidence": row.reason_confidence,
            "props": json.loads(row.props) if row.props else None, "type": row.link_type, "origin": row.origin,
            "two_way": row.two_way}


def _kinds(session: Session, used: set[str]) -> list[dict]:
    """The kinds of link a person added, where a link here is one."""
    rows = session.scalars(select(RelationType).where(RelationType.key.in_(used - set(LINK_TYPES))).order_by(RelationType.key))
    return [{"key": k.key, "name": k.name, "inverse": k.inverse, "directed": bool(k.directed), "colour": k.colour}
            for k in rows]


def export(session: Session, device: str, folder: bool = False) -> dict[str, Any]:
    """Every link, every link taken away and every reply's parent, by sid. `folder`: nothing about a private note."""
    with impersonate_workspace(session, ""):
        notes = _Notes(session, device)
        here = _Here(session, notes)
        closed = notes.private if folder else set()

        def may(pair: Iterable[int]) -> bool:
            return not closed.intersection(pair)

        kept = [pair for pair in here.rows if may(pair)]
        body = {
            "links": [_shown(here.rows[pair], notes, here.at[pair]) for pair in kept],
            "gone": [{"from": notes.sid[a], "to": notes.sid[b], "at": iso(at)}
                     for (a, b), at in sorted(here.gone.items()) if may((a, b))],
            "replies": {notes.sid[child]: notes.sid[parent] for child, parent in notes.parent.items()
                        if parent in notes.sid and may((child, parent))},
            "kinds": _kinds(session, {here.rows[pair].link_type or "" for pair in kept}),
        }
    return {"format": FORMAT, **body, "digest": digest([body])}


def _checked(answer: object) -> dict | None:
    """The other computer's list; None from an older version, which sends none."""
    if answer is None:
        return None
    if not isinstance(answer, dict) or answer.get("format") != FORMAT:
        raise SegmentError(DAMAGED)
    body = {k: answer.get(k) for k in ("links", "gone", "replies", "kinds")}
    if not _whole(body) or answer.get("digest") != digest([body]):
        raise SegmentError(DAMAGED)
    return _in_order(body)


def _in_order(body: dict) -> dict:
    """What is in order of a list that came whole; the rest is left out and counted (L-general-5502). A link taken off
    is named in `gone`, so one missing here takes nothing away."""
    kept = {k: [x for x in body[k] if _line(x)] for k in ("links", "gone")}
    kept["kinds"] = [x for x in body["kinds"] if storable(x)]
    kept["replies"] = {k: v for k, v in body["replies"].items() if isinstance(v, str) and storable([k, v])}
    return {**kept, "damaged": sum(len(body[k]) - len(kept[k]) for k in body)}


def _whole(body: dict) -> bool:
    return all(isinstance(body[k], list) for k in ("links", "gone", "kinds")) and isinstance(body["replies"], dict)


def _line(x: object) -> bool:
    return (isinstance(x, dict) and isinstance(x.get("from"), str) and isinstance(x.get("to"), str)
            and when(x.get("at")) is not None and storable(x))


class _Sealed(Exception):
    """A reason or property that cannot be opened, or stored sealed, without a key this notebook does not hold now."""


class _Apply:
    def __init__(self, session: Session, me: str, body: dict, both: Keys | None) -> None:
        self.session, self.both, self.key = session, both, both[1] if both else vault.key()
        self.notes = _Notes(session, me)
        self.here = _Here(session, self.notes)
        self.types = self._add_kinds(body["kinds"])
        self.replies = body["replies"]

    def _add_kinds(self, kinds: list) -> dict[str, str]:
        """Their key for each kind of link, and the key it has here."""
        out = {}
        for kind in kinds:
            if not isinstance(kind, dict) or not isinstance(kind.get("key"), str):
                continue
            known = relation_types.kinds(self.session)
            name = str(kind.get("name") or "")
            same = next((k for k, v in known.items() if v["name"].casefold() == name.casefold()), None)
            if kind["key"] not in known and same is None:
                try:
                    relation_types.create(self.session, name=name, inverse=kind.get("inverse"),
                                          directed=bool(kind.get("directed")), colour=kind.get("colour"), key=kind["key"])
                except (Conflict, Invalid):
                    continue
            out[kind["key"]] = kind["key"] if kind["key"] in relation_types.kinds(self.session) else same or ""
        return out

    def _ends(self, line: dict) -> Pair | None:
        source, target = self.notes.local.get(line["from"]), self.notes.local.get(line["to"])
        return (source, target) if source is not None and target is not None and source != target else None

    def _stored(self, value: object, private: bool) -> str | dict | None:
        """A reason or the properties in the form they are stored here: opened with the sender's key, sealed with ours."""
        if value in (None, "", {}):
            return None
        if isinstance(value, str) and crypto.is_encrypted(value):
            try:
                text = crypto.decrypt(self.both[0], value) if self.both else None
            except crypto.DecryptionError:
                text = None
            if text is None:
                raise _Sealed
            if private:
                return crypto.encrypt(self.key, text)
            return text
        if not private:
            return value if isinstance(value, (str, dict)) else None
        if self.key is None:
            raise _Sealed
        return crypto.encrypt(self.key, value if isinstance(value, str) else json.dumps(value))

    def _values(self, line: dict, ends: Pair) -> dict[str, Any]:
        private = not self.notes.private.isdisjoint(ends)
        reason, props = self._stored(line.get("reason"), private), self._stored(line.get("props"), private)
        if isinstance(props, str) and not private:
            props = json.loads(props)  # sealed there, readable here: the object it was
        kind = line.get("type")
        kind = self.types.get(kind, kind) if isinstance(kind, str) else None
        confidence, two_way = line.get("confidence"), line.get("two_way")
        return {"source_entry_id": ends[0], "target_entry_id": ends[1], "reason": reason, "props": props,
                "link_type": kind if manager_links.is_link_type(self.session, kind) else None,
                "origin": "wiki" if line.get("origin") == "wiki" else None,
                "reason_confidence": float(confidence) if isinstance(confidence, (int, float)) else None,
                "two_way": two_way if isinstance(two_way, bool) else None}

    def _log(self, action: str, ends: Pair, at: str) -> None:
        manager.log_action(self.session, action, "entry", ends[0], f"-> entry {ends[1]} at {at}")

    def link(self, line: dict) -> str:
        ends = self._ends(line)
        if ends is None:
            return "same"  # an end that stayed home or has not arrived: read again at the next sync
        pair, at = _pair(*ends), when(line["at"])
        if pair in self.here.at and at <= self.here.at[pair]:
            return "same"
        try:
            values = self._values(line, ends)
        except _Sealed:
            return "waiting"
        held = self.here.rows.get(pair)
        if held is None:
            row = EntryLink(source_entry_id=ends[0], target_entry_id=ends[1], workspace_id=self.notes.space[ends[0]],
                            created_at=when(line.get("created_at")) or at)
            self.session.add(row)
            self.session.flush()
            link_id = row.id
        else:
            link_id = held.id
        # A Core write: the columns open what they read, so the attribute would compare words with ciphertext.
        self.session.execute(update(EntryLink).where(EntryLink.id == link_id).values(**values)
                             .execution_options(synchronize_session=False))
        self._log("linked" if held is None else "relinked", ends, line["at"])
        self.here.at[pair] = at
        return "applied"

    def take_away(self, line: dict) -> str:
        ends = self._ends(line)
        held = self.here.rows.get(_pair(*ends)) if ends else None
        if held is None or when(line["at"]) <= self.here.at[_pair(*ends)]:
            return "same"
        self.session.delete(self.session.get(EntryLink, held.id))
        self._log("unlinked", (held.source_entry_id, held.target_entry_id), line["at"])
        return "applied"

    def reply(self, line: tuple[object, object]) -> str:
        child, parent = (self.notes.local.get(s) if isinstance(s, str) else None for s in line)
        if child is None or parent is None or child in self.notes.parent or self._above(parent, child):
            return "same"
        table = Entry.__table__  # its time is given, or the column would move it: a reply filed is not an edit
        self.session.execute(update(table).where(table.c.id == child).values(parent_id=parent, updated_at=table.c.updated_at))
        self.notes.parent[child] = parent
        return "applied"

    def _above(self, note: int | None, wanted: int) -> bool:
        """`wanted` is `note` or something it answers, so hanging it there would make a loop."""
        seen: set[int] = set()
        while note is not None and note not in seen:
            if note == wanted:
                return True
            seen.add(note)
            note = self.notes.parent.get(note)
        return False


def pull(session: Session, me: str, answer: object, both: Keys | None) -> dict[str, int]:
    """The other computer's list into this notebook, as `sync_extras_apply.pull_extras` left it; counts."""
    body = _checked(answer)
    report = {"links": 0, "waiting": 0, "damaged": 0}
    if body is None:
        return report
    report["damaged"] = body["damaged"]
    apply = _Apply(session, me, body, both)
    work = [(apply.link, x) for x in body["links"]] + [(apply.take_away, x) for x in body["gone"]] + [
        (apply.reply, x) for x in body["replies"].items()]
    for start in range(0, len(work), BATCH):
        for do, line in work[start:start + BATCH]:
            outcome = do(line)
            report["links"] += outcome == "applied"
            report["waiting"] += outcome == "waiting"
        session.commit()
        session.expire_all()  # the writes above went past the loaded rows
    return report
