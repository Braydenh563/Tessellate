"""Rows that are neither notes nor documents across a sync (L-general-3191): one engine, and a `Kind` for each
(`sync_reminders`, `sync_bookmarks`).

They go beside the manifest as the links do, each row whole, read after the notes and documents they hang on. What
each side held after the last sync is kept (`sync_state.peer(...)["rows"]`), so a change made on one computer only is
taken whatever the clocks say, and only a row changed on both goes by the later time. A row missing from the list is
never removed here: a backup put back must not empty the other computer.

What is private stays home, by either way: these rows are stored in plain words on a private note, and a pass holds
no key to seal them with. So a row in a private space, or on a private note or document, is not sent, and one that is
private here is not written to. One whose private note was deleted for good stays too (`entry/stay_home.py`).
`sync_left` says how many stayed.

A row's version is its hash and the time of its last change (`_version`): by the hash alone, a change taken back looks
like no change at all, and the two computers would stay different.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.core import clock, sync_state
from tessellate.core.database import Space, impersonate_workspace
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import import_spaces, manager, stay_home, sync_here
from tessellate.entry.bin import including_binned
from tessellate.entry.sync_facts import gone_here, iso, own_id, storable, utc, when
from tessellate.entry.sync_segments import DAMAGED, SID, SegmentError, digest

FORMAT = 1
#: Rows per commit: a pull cut off part way keeps what it had.
BATCH = 200
#: Said once of a row changed here that is private on the other computer now: it has no seal of its own.
KEPT_OPEN = ("Made private on the other computer; kept here because it was written or changed on this computer, "
             "so it is still readable here.")


class Kind:
    """One table's way across: its columns as a plain record, and back."""

    name: str
    model: type
    #: What the app calls one, for the count of what stayed.
    said: str
    #: With no recycle bin to say it, what was deleted is told by the log's line about it.
    binned = True
    #: Whether a row can be put on notes and documents beside its owner (`attached`).
    attaches = False

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        """What each row hangs on, by sid; None for a row whose owner is private."""
        return {}

    def record(self, row: Any) -> dict[str, Any]:
        raise NotImplementedError

    def values(self, line: dict) -> dict[str, Any]:
        """The columns for a record from the other computer, checked; ValueError for one that cannot be stored."""
        raise NotImplementedError

    def owned_by(self, session: Session, names: Any, line: dict) -> dict[str, int] | None:
        """The columns naming what the row hangs on here; None when that is not here, or is private here."""
        return {}

    def words(self, row: Any) -> str:
        """What the activity log calls the row."""
        raise NotImplementedError

    def changing(self, row: Any, values: dict[str, Any]) -> dict[str, Any]:
        """What else changes on a row here that is about to take `values`."""
        return {}

    def remove(self, session: Session, row: Any) -> None:
        """Delete a row for good, with no bin."""
        raise NotImplementedError

    def end(self, session: Session, row: Any) -> bool:
        """The other computer deleted this one for good; False when there is nothing to do."""
        self.remove(session, row)
        return True

    def attached(self, session: Session, names: Any) -> dict[int, list[str]]:
        """What each row is put on beside its owner (a saved link's notes and documents), as `kind|sid`. Out of the
        record: an older version sends none, and that is not the same as nothing."""
        return {}

    def attach(self, session: Session, names: Any, row_id: int, on: str, put: bool) -> bool:
        """Put on or taken off one of them; False when that is not here, or is private here."""
        return False


class _Held(NamedTuple):
    row: Any
    record: dict[str, Any]
    at: datetime


def _changed_at(session: Session, kind: str) -> dict[int, datetime]:
    """When each row was last changed: the newest line about it, by the time on the computer where it was made."""
    out = {}
    for row_id, payload, logged in session.execute(
            select(AuditLog.entity_id, AuditLog.payload, AuditLog.created_at)
            .where(AuditLog.entity_type == kind, AuditLog.entity_id.is_not(None)).order_by(AuditLog.id)):
        out[row_id] = when(payload.get("at") if isinstance(payload, dict) else None) or utc(logged)
    return out


class _Here:
    """This notebook's rows of one kind: the ones that may travel, and where the other computer's landed."""

    def __init__(self, session: Session, names: Any, kind: Kind, landed: dict[str, list]) -> None:
        private = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
        rows = {row.id: row for row in session.scalars(select(kind.model).order_by(kind.model.id))}
        self.device = names.device
        self.known = {sid: i for sid, (i, mark) in landed.items() if i in rows and iso(rows[i].created_at) == mark}
        self.sid = {i: sid for sid, i in self.known.items()}
        self.ids = set(rows)
        owners, at = kind.owners(session, names), _changed_at(session, kind.name)
        home = stay_home.of(session, kind.name)
        self.held: dict[int, _Held] = {}
        for i, row in rows.items():
            owner = owners.get(i, {})
            if owner is not None and i not in home and row.workspace_id not in private:
                record = {**kind.record(row), **owner, "space": row.workspace_id or import_spaces.HOME}
                self.held[i] = _Held(row, record, at.get(i) or utc(row.created_at))

    def named(self, row_id: int) -> str:
        return self.sid.get(row_id) or f"{self.device}:{row_id}"

    def local(self, sid: str) -> int | None:
        own = own_id(sid, self.device)
        if own in self.ids and own not in self.sid:
            return own
        return self.known.get(sid)  # one of this computer's own too, once it came back from another


def _landed(data_dir: Path, kind: Kind) -> dict[str, list]:
    return sync_state.arrived(data_dir).get(kind.name, {})


def export(session: Session, data_dir: Path, names: Any, kind: Kind) -> dict[str, Any]:
    """Every row that may leave, whole."""
    with including_binned(session), impersonate_workspace(session, ""):
        here, had = _Here(session, names, kind, _landed(data_dir, kind)), sync_state.held_with_peers(data_dir, kind.name)
        rows = [{**held.record, **import_spaces.sent(session, held.row.workspace_id), "sid": here.named(i),
                 "had": had.get(here.named(i), []), "at": iso(held.at), "created_at": iso(held.row.created_at)} for i, held in here.held.items()]
        ended = [{"sid": sid, "had": had.get(sid, [])} for sid in _gone(session, data_dir, kind, here)]
        attached = kind.attached(session, names)
        # What an older version does not read, under a name of its own: it would trip over a reminder in `gone`.
        more = {"purged": ended if kind.binned else [],
                "home": [{"sid": here.named(i), "had": had.get(here.named(i), [])} for i in sorted(here.ids - set(here.held))],
                "on": {here.named(i): sorted(attached.get(i, [])) for i in here.held} if kind.attaches else {}}
    gone = [] if kind.binned else ended
    return {"format": FORMAT, "rows": rows, "gone": gone, "digest": digest([rows, gone]), "more": more, "more_digest": digest(more)}


def _gone(session: Session, data_dir: Path, kind: Kind, here: _Here) -> list[str]:
    """The rows deleted here for good, by sid: nothing is ever taken as deleted because it is missing. A bin says its
    own delete, so there only what was emptied out of it counts (L-general-3383)."""
    came = {i: sid for sid, (i, _) in _landed(data_dir, kind).items()}
    ids = session.scalars(select(AuditLog.entity_id).where(
        AuditLog.entity_type == kind.name, AuditLog.action == ("purged" if kind.binned else "deleted"), AuditLog.entity_id.is_not(None)).distinct())
    return sorted({came.get(i) or here.named(i) for i in ids if i not in here.ids} - set(here.known))


def forget_lost(session: Session, data_dir: Path, names: Any, kind: Kind) -> None:
    """After a backup was put back: a row that is not in it was not deleted here, so its landing is forgotten."""
    with including_binned(session):
        landed = _landed(data_dir, kind)
        known = _Here(session, names, kind, landed).known
    sync_state.save_arrived_many(data_dir, [(kind.name, sid, None, "") for sid in landed if sid not in known])


class _Unnamed:
    """Where only the count is wanted, nothing needs its name."""

    device = ""

    def of(self, kind: str, local_id: int) -> str:
        return ""


def staying(session: Session, kind: Kind) -> int:
    """How many live rows no sync takes because they are private. In the caller's every space."""
    here = _Here(session, _Unnamed(), kind, {})
    return len(here.ids) - len(here.held)


class _Told(NamedTuple):
    """What the other computer says of one kind."""

    rows: list[dict]
    gone: list[dict]
    #: Private there now, whatever they were before (L-general-3380).
    home: list[dict]
    #: What each row is put on; a row with no word of it comes from an older version.
    on: dict[str, list[str]]
    #: Lines left out for not being in order (L-general-5502), and the rows they name, None where one names none: what
    #: those rows are there is not known, which is not the same as gone.
    damaged: int
    unknown: set[str | None]


def _more(answer: dict) -> tuple[list[dict], list[dict], dict[str, list[str]]]:
    """(purged, home, on), all empty from a version that sends none."""
    more = answer.get("more")
    if more is None:
        return [], [], {}
    if not isinstance(more, dict) or answer.get("more_digest") != digest(more):
        raise SegmentError(DAMAGED)
    purged, home, on = (more.get(k) for k in ("purged", "home", "on"))
    if not isinstance(purged, list) or not isinstance(home, list) or not isinstance(on, dict):
        raise SegmentError(DAMAGED)
    return purged, home, on


def _named(line: object) -> bool:
    """A line naming its row, with the versions of it that computer took from another as words."""
    return (isinstance(line, dict) and isinstance(line.get("sid"), str) and SID.fullmatch(line["sid"]) is not None
            and isinstance(line.get("had"), list) and all(isinstance(v, str) for v in line["had"]))


def _dated(line: object) -> bool:
    """A row's own line, in order: named, with its two times, and nothing in it the notebook cannot keep."""
    return _named(line) and bool(when(line.get("at")) and when(line.get("created_at"))) and storable(line)


def _places(sid: str, spots: object) -> bool:
    return isinstance(spots, list) and all(isinstance(x, str) for x in spots) and storable([sid, spots])


def _sid_of(line: object) -> str | None:
    sid = line.get("sid") if isinstance(line, dict) else None
    return sid if isinstance(sid, str) else None


def _lists(answer: object) -> tuple[list, list]:
    """(rows, gone) of an answer that came whole; anything else is damaged."""
    if not isinstance(answer, dict) or answer.get("format") != FORMAT:
        raise SegmentError(DAMAGED)
    rows, gone = answer.get("rows"), answer.get("gone")
    if not isinstance(rows, list) or not isinstance(gone, list) or answer.get("digest") != digest([rows, gone]):
        raise SegmentError(DAMAGED)
    return rows, gone


def _checked(answer: object) -> _Told | None:
    """The other computer's rows and the ones it deleted or shut away; None from an older version, which sends none."""
    if answer is None:
        return None
    rows, gone = _lists(answer)
    purged, home, on = _more(answer)
    gone = [*gone, *purged]
    good = [[*filter(_dated, rows)], [*filter(_named, gone)], [*filter(_named, home)]]
    placed = {sid: v for sid, v in on.items() if _places(sid, v)}
    kept = {id(x) for told in good for x in told}
    bad = [x for x in [*rows, *gone, *home] if id(x) not in kept]
    unknown = {_sid_of(x) for x in bad}
    return _Told(*good, placed, len(bad) + len(on) - len(placed), unknown | (set(on) - set(placed)))


#: The base of a row given up because it is private on the other computer: made readable there, it may come again.
_SHUT = ["shut"]
#: What a line says beside the row's own record. `had`: what it was when that computer last took it from another one,
#: so a change made there is known for one here that has not read that computer yet.
_BESIDE = ("sid", "had", "at", "created_at", "space_named")


def _hash(record: dict) -> str:
    return digest({k: v for k, v in record.items() if k not in _BESIDE})


def _version(record: dict, at: datetime | None) -> str:
    return f"{_hash(record)}@{iso(at)}"


class _Apply:
    def __init__(self, session: Session, names: Any, peer: str, kind: Kind, landed: dict, base: dict, again: bool = False) -> None:  # noqa: PLR0913
        self.session, self.names, self.peer, self.kind, self.base = session, names, peer, kind, base
        self.here, self.landed = _Here(session, names, kind, landed), landed
        self.marks: list[tuple[str, str, int | None, str]] = []
        #: This computer's own rows that a backup put back here lost, and its log does not say were deleted, may return.
        self.ended = {f"{names.device}:{i}" for i in gone_here(session, kind.name)} if again else None

    def line(self, line: dict, twins: dict[str, int]) -> str:
        """One of their rows, by what each side held after the last sync (`base`: their version then, and ours)."""
        sid, theirs = line["sid"], _version(line, when(line["at"]))
        local, was = self.here.local(sid), self.base.get(sid)
        if local is None:
            if was != _SHUT and (was is not None or sid in self.landed or self._is_ended(sid)):
                return "same"  # removed here since: it does not come back, from this computer or another
            twin = twins.pop(_hash(line), None)
            return self._adopt(line, theirs, twin) if twin is not None else self._write(line, theirs, None)
        held = self.here.held.get(local)
        if held is None:
            return "same"  # private here
        mine = _version(held.record, held.at)
        if _hash(held.record) == _hash(line):
            self.base[sid] = [theirs, mine]
            return "same"
        if was is not None and was[0] == theirs:
            return "same"  # changed only here
        if self._only_there(was, mine, line):
            return self._write(line, theirs, held)
        if (when(line["at"]), self.peer) > (held.at, self.names.device):
            done = self._write(line, theirs, held, clash=True)
            return "conflicts" if done == "applied" else done
        self.base[sid] = [theirs, mine, "ours"]
        return "conflicts"

    def _is_ended(self, sid: str) -> bool:
        return sid.startswith(f"{self.names.device}:") if self.ended is None else sid in self.ended

    @staticmethod
    def _only_there(was: list | None, mine: str, line: dict) -> bool:
        """Unchanged here since the last sync, or theirs is made from this very one. A base with a third part is one
        they never took, so what they have now was not made from it."""
        return (was is not None and was[1:] == [mine]) or mine in line["had"]

    def take_away(self, line: dict) -> str:
        """One they deleted: gone here too, unless it was changed here since they had it."""
        local, was = self.here.local(line["sid"]), self.base.get(line["sid"])
        held = self.here.held.get(local) if local is not None else None
        if held is None:
            return "same"
        if not self._only_there(was, _version(held.record, held.at), line):
            return "same"
        return "applied" if self.kind.end(self.session, held.row) else "same"

    def shut_away(self, line: dict) -> str:
        """One that is private on the other computer now: it goes from here, with its words in the log. One changed here
        since they had it stays, and says so once: a reminder or a saved link has no seal of its own."""
        sid = line["sid"]
        local, was = self.here.local(sid), self.base.get(sid)
        held = self.here.held.get(local) if local is not None else None
        if held is None:
            return "same"
        # By its time alone: its note may have gone just now, which changes the record and not the row. A base with a
        # third part names a version of ours they never took, so they do not know it (`_only_there`).
        known = {v.rpartition("@")[2] for v in [*(was[1:] if was and len(was) == 2 else []), *line["had"]]}
        if sync_here.changed(self.session, self.kind.name, local) and iso(held.at) not in known:
            said = sync_here.said_kept(self.session, self.kind.name, local)
            if not said:
                manager.log_action(self.session, "kept", self.kind.name, local, KEPT_OPEN)
            return "same" if said else "conflicts"
        about = (AuditLog.entity_type == self.kind.name, AuditLog.entity_id == local)
        self.kind.remove(self.session, held.row)
        # Said as withdrawn, never as deleted: a delete would be told to the computer that still has it.
        self.session.execute(update(AuditLog).where(*about).values(detail=None, payload=None))
        self.session.execute(update(AuditLog).where(*about, AuditLog.action.in_(("deleted", "purged"))).values(action="withdrawn"))
        self.marks.append((self.kind.name, sid, None, ""))
        self.landed.pop(sid, None)
        self.base[sid] = _SHUT
        return "applied"

    def attach(self, on: dict[str, list[str]], base: dict[str, list[str]], unknown: set[str | None]) -> dict[str, list[str]]:
        """What each row is put on, three ways against what both had (`base`), so one taken off here is not put back
        and one whose note is not here yet is tried again. The next base; of a row whose line could not be read, the last one."""
        have = self.kind.attached(self.session, self.names)
        out = {sid: was for sid, was in base.items() if sid not in on and (sid in unknown or None in unknown)}
        for sid, theirs in on.items():
            local = self.here.local(sid)
            if local is None or (local not in self.here.held and local in self.here.ids):
                continue
            mine, was = set(have.get(local, [])), set(base.get(sid, []))
            put = {x for x in set(theirs) - mine - was if self.kind.attach(self.session, self.names, local, x, True)}
            for x in (mine & was) - set(theirs):
                self.kind.attach(self.session, self.names, local, x, False)
            out[sid] = sorted(set(theirs) & (mine | put | was))
        return out

    def _adopt(self, line: dict, theirs: str, local: int) -> str:
        """The same row made on both computers before they met: one row, under the other computer's name."""
        held = self.here.held[local]
        self.marks.append((self.kind.name, line["sid"], local, iso(held.row.created_at)))
        self.base[line["sid"]] = [theirs, _version(held.record, held.at)]
        return "same"

    def _write(self, line: dict, theirs: str, held: _Held | None, clash: bool = False) -> str:
        owner = self.kind.owned_by(self.session, self.names, line)
        space = import_spaces.here(self.session, line)
        if owner is None or (space is not None and space.is_private):
            return "same"  # its note is not here, or it would hang on something private: read again at the next sync
        try:
            values = {**self.kind.values(line), **owner}
        except (ValueError, TypeError, AttributeError, KeyError, OverflowError):
            return "same"
        before = self.kind.words(held.row) if held else ""
        values["workspace_id"] = import_spaces.land(self.session, line)
        row = held.row if held else self.kind.model(created_at=clock.naive_utc(when(line["created_at"])))
        values.update(self.kind.changing(row, values) if held else {})
        for name, value in values.items():
            setattr(row, name, value)
        if held is None:
            self.session.add(row)
        self.session.flush()
        if held is None:
            self.marks.append((self.kind.name, line["sid"], row.id, iso(row.created_at)))
        detail = f"the other computer's was later; here it was: {before}" if clash else self.kind.words(row)
        manager.log_action(self.session, "edited" if held else "created", self.kind.name, row.id, detail[:300],
                           payload={"at": line["at"]})
        owned = {k: v for k, v in line.items() if k in ("note", "document")}
        now = {**self.kind.record(row), **owned, "space": values["workspace_id"]}
        self.base[line["sid"]] = [theirs, _version(now, when(line["at"]))]
        return "applied"


def _work(session: Session, data_dir: Path, apply: _Apply, work: list, report: dict[str, int]) -> None:
    for start in range(0, len(work), BATCH):
        for do, given in work[start:start + BATCH]:
            report[do(*given)] += 1
        # Before the commit: a committed row with no mark would go back as this computer's own, a second copy.
        sync_state.save_arrived_many(data_dir, apply.marks)
        apply.marks = []
        session.commit()


def _twins(here: _Here, listed: set[str]) -> dict[str, int]:
    """Rows made here that the other computer has never had, by what they say."""
    return {_hash(held.record): i for i, held in here.held.items() if i not in here.sid and here.named(i) not in listed}


def _attached(data_dir: Path, peer: str, apply: _Apply, body: _Told) -> object:
    """The base the next sync compares what rows are attached to with; another kind's list leaves it alone."""
    before = sync_state.peer(data_dir, peer).get("attached")
    return apply.attach(body.on, before if isinstance(before, dict) else {}, body.unknown) if body.on else before


def pull(session: Session, data_dir: Path, names: Any, peer: str, answer: object, kind: Kind) -> dict[str, int]:  # noqa: PLR0913
    """The other computer's rows into this notebook; counts. In the caller's `acting_as` and every space."""
    body, report = _checked(answer), {"applied": 0, "same": 0, "conflicts": 0, "damaged": 0}
    if body is None:
        return report
    report["damaged"] = body.damaged
    lines = body.rows
    kept = sync_state.peer(data_dir, peer).get("rows")
    kept = kept if isinstance(kept, dict) else {}
    with including_binned(session):
        apply = _Apply(session, names, peer, kind, _landed(data_dir, kind), dict(kept.get(kind.name) or {}),
                       sync_state.behind(data_dir, peer))
        listed = {x["sid"] for x in [*lines, *body.home]} | (body.unknown - {None})
        twins = _twins(apply.here, listed)
        work = [(apply.line, (line, twins)) for line in lines] + [(apply.take_away, (line,)) for line in body.gone]
        work += [(apply.shut_away, (line,)) for line in body.home]
        _work(session, data_dir, apply, work, report)
        apply.here = _Here(session, names, kind, _landed(data_dir, kind))
        on = _attached(data_dir, peer, apply, body)
        session.commit()
        base = {sid: was for sid, was in apply.base.items() if sid in listed or None in body.unknown or apply.here.local(sid) is not None}
    sync_state.save_peer(data_dir, peer, rows={**kept, kind.name: base}, attached=on)
    return report
