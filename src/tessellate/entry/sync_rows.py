"""Rows that are neither notes nor documents across a sync (L-general-3191): one engine, and a `Kind` for each
(`sync_reminders`, `sync_bookmarks`, `sync_media`, `sync_people`, `sync_goals`, `sync_chats`).

They go beside the manifest as the links do, each row whole, read after the notes and documents they hang on. What
each side held after the last sync is kept (`sync_state.peer(...)["rows"]`), so a change made on one computer only is
taken whatever the clocks say, and only a row changed on both goes by the later time. A row missing from the list is
never removed here: a backup put back must not empty the other computer.

What is private stays home, by either way: these rows are stored in plain words on a private note, and a pass holds
no key to seal them with. So a row in a private space, or on a private note or document, is not sent, and one that is
private here is not written to. One whose private note was deleted for good stays too (`entry/stay_home.py`).
`sync_left` says how many stayed.

A `heavy` kind (one with long words) lists only each row's hash; the other computer asks for the rows it wants
(`bodies`). A kind that is a file as well has a `folder`: the rows land first and `sync_bytes` brings the files after.

Where both changed a row the later one stands, and words only the other had are kept: in the log's line, or for a
kind that has a `spare` as a row of their own, which goes back to the other computer too.

A row of a kind that `withdraws` made private after it went out is named to the other computer, by its number only,
and its copy there goes, unless it was changed there.

A row's version is its hash and the time of its last change (`_version`): by the hash alone, a change taken back looks
like no change at all, and the two computers would stay different.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from tessellate.core import clock, sync_state
from tessellate.core.database import Space, impersonate_workspace
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import import_spaces, manager, stay_home
from tessellate.entry.bin import including_binned
from tessellate.entry.sync_facts import iso, utc, when
from tessellate.entry.sync_segments import DAMAGED, SegmentError, digest
from tessellate.repo import Invalid

FORMAT = 1
#: Rows per commit: a pull cut off part way keeps what it had.
BATCH = 200
#: Whole rows of a heavy kind per question (`sync_extras.MAX_ITEMS`).
ASKED = 50


class Kind:
    """One table's way across: its columns as a plain record, and back."""

    name: str
    model: type
    #: What the app calls one, for the count of what stayed.
    said: str
    #: With no recycle bin to say it, what was deleted is told by the log's line about it.
    binned = True
    #: Its rows are long, so the list has their hashes and the wanted ones are asked for.
    heavy = False
    #: One deleted can be put back by Undo with its own number, so its place here is not kept shut.
    returns = False
    #: One made private after it went out is taken back from the other computer.
    withdraws = False
    #: Where under the data folder its files are, for a kind whose rows have one (`filename`).
    folder = ""
    #: The parts of a line that `owners` gives.
    owns: tuple[str, ...] = ("note", "document")

    def ready(self, row: Any) -> bool:
        """Whether the row is finished: one being made is not read yet."""
        return True

    def changed(self, row: Any) -> datetime | None:
        """When the row was last changed, for a table that says; else the log does."""
        return None

    def whole(self, session: Session, names: Any, row: Any) -> dict[str, Any]:
        """`record`, with what the row keeps in other tables."""
        return self.record(row)

    def placed(self, session: Session, line: dict, space: str) -> dict[str, Any]:
        """The columns that depend on the space the row lands in."""
        return {}

    def same(self, session: Session, line: dict) -> int | None:
        """The row here that is this very one though no sync brought it (a backup put back on both computers)."""
        return None

    def arrive(self, session: Session, names: Any, row: Any, line: dict) -> None:
        """Write what the row keeps in other tables."""

    def spare(self, names: Any, mine: dict, theirs: dict) -> dict[str, Any] | None:
        """This computer's version as a row of its own, when `theirs` replaces words that only it had."""
        return None

    def lost(self, session: Session, names: Any, row: Any, theirs: dict) -> None:
        """Keep the words of a row `theirs` is about to replace, for a kind that keeps them somewhere else."""

    def settled(self, session: Session, names: Any) -> None:
        """After every row of the kind is in."""

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        """What each row hangs on, by sid; None for a row whose owner is private."""
        return {}

    def unsure(self, session: Session, names: Any) -> set[int]:
        """Rows that may be private and nobody can tell now: not told of, and not taken back either."""
        return set()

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

    def remove(self, session: Session, names: Any, row: Any, private: bool) -> bool:
        """Delete a row the other computer deleted or, `private`, made private; False when it is still needed here."""
        raise NotImplementedError


class _Held(NamedTuple):
    row: Any
    record: dict[str, Any]
    at: datetime


def _changed_at(session: Session, kind: str, only: set[int] | None) -> dict[int, datetime]:
    """When each row was last changed: the newest line about it, by the time on the computer where it was made."""
    out = {}
    about = AuditLog.entity_id.is_not(None) if only is None else AuditLog.entity_id.in_(only)
    for row_id, payload, logged in session.execute(
            select(AuditLog.entity_id, AuditLog.payload, AuditLog.created_at)
            .where(AuditLog.entity_type == kind, about).order_by(AuditLog.id)):
        out[row_id] = when(payload.get("at") if isinstance(payload, dict) else None) or utc(logged)
    return out


def _rows_of(session: Session, names: Any, kind: Kind, only: set[int] | None = None) -> tuple[dict[int, Any], dict[int, dict]]:
    """(every row by id, what each one that may leave hangs on)."""
    query = select(kind.model).order_by(kind.model.id)
    if only is not None:
        query = query.where(kind.model.id.in_(only))
    rows = {row.id: row for row in session.scalars(query) if kind.ready(row)}
    private = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
    owners, home = kind.owners(session, names), stay_home.of(session, kind.name)
    return rows, {i: owners.get(i) or {} for i, row in rows.items()
                  if owners.get(i, {}) is not None and i not in home and getattr(row, "workspace_id", None) not in private}


class _Here:
    """This notebook's rows of one kind: the ones that may travel, and where the other computer's landed."""

    def __init__(self, session: Session, names: Any, kind: Kind, landed: dict[str, list], only: set[int] | None = None) -> None:  # noqa: PLR0913
        only = only if only is not None and len(only) <= BATCH else None
        rows, leave = _rows_of(session, names, kind, only)
        self.device = names.device
        self.known = {sid: i for sid, (i, mark) in landed.items() if i in rows and iso(rows[i].created_at) == mark}
        self.sid = {i: sid for sid, i in self.known.items()}
        self.ids = set(rows)
        at = _changed_at(session, kind.name, only)
        self.held: dict[int, _Held] = {}
        for i, owner in leave.items():
            row = rows[i]
            record = {**kind.whole(session, names, row), **owner, **_space_of(row)}
            self.held[i] = _Held(row, record, utc(kind.changed(row) or at.get(i) or row.created_at))

    def named(self, row_id: int) -> str:
        return self.sid.get(row_id) or f"{self.device}:{row_id}"

    def local(self, sid: str) -> int | None:
        device, _, number = sid.partition(":")
        if device == self.device:
            return int(number) if number.isdigit() and int(number) in self.ids else None
        return self.known.get(sid)


def _space_of(row: Any) -> dict[str, str]:
    """A goal is in no space."""
    return {"space": row.workspace_id or import_spaces.HOME} if hasattr(row, "workspace_id") else {}


def _landed(data_dir: Path, kind: Kind) -> dict[str, list]:
    return sync_state.arrived(data_dir).get(kind.name, {})


class _Peers(NamedTuple):
    """What this computer took from the others: `had`, their version of each row; `took`, that version by what the row
    became here. The two differ where something could not land (a link to a note that is not here)."""

    had: dict[str, list[str]]
    took: dict[str, dict[str, str]]


def _peers(data_dir: Path, kind: Kind) -> _Peers:
    pairs = sync_state.held_with_peers(data_dir, kind.name)
    return _Peers({sid: [theirs for theirs, _ in found] for sid, found in pairs.items()},
                  {sid: {ours: theirs for theirs, ours in found} for sid, found in pairs.items()})


def _line(session: Session, here: _Here, peers: "_Peers", i: int) -> dict[str, Any]:
    held, sid = here.held[i], here.named(i)
    came = peers.took.get(sid, {}).get(_version(held.record, held.at))
    space = import_spaces.sent(session, held.row.workspace_id) if "space" in held.record else {}
    return {**held.record, **space, "sid": sid, "had": peers.had.get(sid, []), "at": iso(held.at),
            "created_at": iso(held.row.created_at), **({"as": came} if came else {})}


def export(session: Session, data_dir: Path, names: Any, kind: Kind) -> dict[str, Any]:
    """Every row that may leave, whole, or its hash for a heavy kind; and the ones to take away."""
    with including_binned(session), impersonate_workspace(session, ""):
        here, peers = _Here(session, names, kind, _landed(data_dir, kind)), _peers(data_dir, kind)
        had, unsure = peers.had, kind.unsure(session, names)
        rows = [_line(session, here, peers, i) for i in here.held if i not in unsure]
        if kind.heavy:
            rows = [{**{k: line[k] for k in _LISTED if k in line}, "hash": _hash(line)} for line in rows]
        gone: list[dict[str, Any]] = [{"sid": sid, "had": had.get(sid, [])} for sid in _gone(session, data_dir, kind, here)]
        if kind.withdraws:
            gone += [{"sid": here.named(i), "had": had.get(here.named(i), []), "private": True}
                     for i in sorted(here.ids - set(here.held)) if i not in here.sid]
    return {"format": FORMAT, "rows": rows, "gone": gone, "digest": digest([rows, gone])}


def _asked(session: Session, data_dir: Path, names: Any, kind: Kind, sids: list[str]) -> tuple[_Here, dict[str, int]]:
    """These rows alone, read the way `export` reads them all, and which of them may leave."""
    landed, own = _landed(data_dir, kind), f"{names.device}:"
    ids = {sid: landed[sid][0] if sid in landed else int(sid[len(own):]) for sid in sids
           if sid in landed or (sid.startswith(own) and sid[len(own):].isdigit())}
    here = _Here(session, names, kind, landed, set(ids.values()))
    unsure = kind.unsure(session, names)
    return here, {sid: i for sid in ids if (i := here.local(sid)) in here.held and i not in unsure}


def bodies(session: Session, data_dir: Path, names: Any, kind: Kind, sids: list[str]) -> list[dict[str, Any]]:
    """The asked rows of a heavy kind, whole. In the caller's every space."""
    here, ids = _asked(session, data_dir, names, kind, sids)
    peers = _peers(data_dir, kind)
    return [_line(session, here, peers, i) for i in ids.values()]


def leaving(session: Session, data_dir: Path, names: Any, kind: Kind, sid: str) -> Any | None:  # noqa: PLR0913
    """The row `sid` names, if it is here and may leave. In the caller's every space."""
    here, ids = _asked(session, data_dir, names, kind, [sid])
    return here.held[ids[sid]].row if sid in ids else None


def _gone(session: Session, data_dir: Path, kind: Kind, here: _Here) -> list[str]:
    """The rows deleted here, by sid: nothing is ever taken as deleted because it is missing."""
    if kind.binned:
        return []
    came = {i: sid for sid, (i, _) in _landed(data_dir, kind).items()}
    ids = session.scalars(select(AuditLog.entity_id).where(
        AuditLog.entity_type == kind.name, AuditLog.action == "deleted", AuditLog.entity_id.is_not(None)).distinct())
    return sorted(came.get(i) or here.named(i) for i in ids if i not in here.ids)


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

    def note(self, entry_id: int | None) -> str | None:
        return None


def staying(session: Session, kind: Kind) -> int:
    """How many live rows no sync takes because they are private. In the caller's every space."""
    rows, leave = _rows_of(session, _Unnamed(), kind)
    return len(rows) - len(leave)


def _checked(answer: object) -> tuple[list[dict], list[dict]] | None:
    """The other computer's rows and the ones it deleted; None from an older version, which sends none."""
    if answer is None:
        return None
    if not isinstance(answer, dict) or answer.get("format") != FORMAT:
        raise SegmentError(DAMAGED)
    rows, gone = answer.get("rows"), answer.get("gone")
    if not isinstance(rows, list) or not isinstance(gone, list) or answer.get("digest") != digest([rows, gone]):
        raise SegmentError(DAMAGED)
    if not all(map(_is_line, [*rows, *gone])) or not all(when(x.get("at")) and when(x.get("created_at")) for x in rows):
        raise SegmentError(DAMAGED)
    return rows, gone


def _is_line(x: object) -> bool:
    return (isinstance(x, dict) and isinstance(x.get("sid"), str) and bool(x["sid"].partition(":")[2])
            and isinstance(x.get("had"), list) and isinstance(x.get("hash", ""), str))


#: What a line says beside the row's own record. `had`: what it was when that computer last took it from another one,
#: so a change made there is known for one here that has not read that computer yet. `as`: the version it took, for a row
#: that came from another computer and has not changed since, though it may not be all there (`_Peers`).
_BESIDE = ("sid", "had", "at", "created_at", "space_named", "hash", "as")
#: What the list says of a heavy kind's row, beside its hash.
_LISTED = ("sid", "had", "at", "created_at", "as")


def _hash(record: dict) -> str:
    return str(record["hash"]) if "hash" in record else digest({k: v for k, v in record.items() if k not in _BESIDE})


def _version(record: dict, at: datetime | None) -> str:
    return f"{_hash(record)}@{iso(at)}"


class _Apply:
    def __init__(self, session: Session, names: Any, peer: str, kind: Kind, landed: dict, base: dict, link: Any = None) -> None:  # noqa: PLR0913
        self.session, self.names, self.peer, self.kind, self.base, self.link = session, names, peer, kind, base, link
        self.bodies: dict[str, dict] = {}
        self.here, self.landed = _Here(session, names, kind, landed), landed
        self.marks: list[tuple[str, str, int | None, str]] = []

    def ask_for(self, lines: list[dict]) -> None:
        """The whole rows behind these listed ones, for the ones that may be written."""
        if not self.kind.heavy:
            return
        wanted = [x["sid"] for x in lines if self._news(x)]
        self.bodies = {x["sid"]: x for x in (self.link.items(self.kind.name, wanted, self.names.device) if wanted else [])
                       if isinstance(x, dict) and x.get("sid") in wanted and when(x.get("at")) and when(x.get("created_at"))}

    def _news(self, line: dict) -> bool:
        local, was = self.here.local(line["sid"]), self.base.get(line["sid"])
        if local is None:
            return was is None and line["sid"] not in self.landed
        held = self.here.held.get(local)
        return (held is not None and _hash(held.record) != _hash(line) and line.get("as") != _version(held.record, held.at)
                and (was is None or was[0] != _version(line, when(line["at"]))))

    def line(self, line: dict, twins: dict[str, int]) -> str:
        """One of their rows, by what each side held after the last sync (`base`: their version then, and ours)."""
        sid, theirs = line["sid"], _version(line, when(line["at"]))
        local, was = self.here.local(sid), self.base.get(sid)
        if local is None:
            if was is not None or sid in self.landed or sid.startswith(f"{self.names.device}:"):
                return "same"  # removed here since: it does not come back, from this computer or another
            twin = twins.pop(_hash(line), None)
            return self._adopt(line, theirs, twin) if twin is not None else self._write(line, None)
        held = self.here.held.get(local)
        if held is None:
            return "same"  # private here
        mine = _version(held.record, held.at)
        if _hash(held.record) == _hash(line) or line.get("as") == mine:
            self.base[sid] = [theirs, mine]
            return "same"
        if was is not None and was[0] == theirs:
            return "same"  # changed only here
        if self._only_there(was, mine, line):
            return self._write(line, held)
        return self._later(line, held)

    def _later(self, line: dict, held: _Held) -> str:
        """Changed on both: the later one stands."""
        if (when(line["at"]), self.peer) > (held.at, self.names.device):
            done = self._write(line, held, clash=True)
            return "conflicts" if done == "applied" else done
        self.base[line["sid"]] = [_version(line, when(line["at"])), _version(held.record, held.at), "ours"]
        return "conflicts"

    @staticmethod
    def _only_there(was: list | None, mine: str, line: dict) -> bool:
        """Says here what it said at the last sync (a link to a private note is not told), or theirs is made from this very one. A base with a third part is one
        they never took, so what they have now was not made from it."""
        same = was is not None and len(was) == 2 and was[1].partition("@")[0] == mine.partition("@")[0]
        return same or mine in line["had"]

    def take_away(self, line: dict) -> str:
        """One they deleted or made private: gone here too, unless it was changed here since they had it."""
        private = line.get("private") is True
        if private and not (self.kind.withdraws and line["sid"].startswith(f"{self.peer}:")):
            return "same"
        local, was = self.here.local(line["sid"]), self.base.get(line["sid"])
        held = self.here.held.get(local) if local is not None else None
        if held is None:
            return "same"
        if not self._only_there(was, _version(held.record, held.at), line):
            return "same"
        if not self.kind.remove(self.session, self.names, held.row, private):
            return "same"
        if private or self.kind.returns:  # made ordinary again there, or undone, it comes again
            self.marks.append((self.kind.name, line["sid"], None, ""))
            self.base.pop(line["sid"], None)
        return "applied"

    def _adopt(self, line: dict, theirs: str, local: int) -> str:
        """The same row made on both computers before they met: one row, under the other computer's name."""
        held = self.here.held[local]
        self.marks.append((self.kind.name, line["sid"], local, iso(held.row.created_at)))
        self.base[line["sid"]] = [theirs, _version(held.record, held.at)]
        return "same"

    def _met(self, line: dict) -> str | None:
        """The very row is here though no sync brought it: one row, under the other computer's name."""
        local = self.kind.same(self.session, line)
        if local is None or local not in self.here.ids or local in self.here.sid:
            return None
        held = self.here.held.get(local)
        if held is None:
            return "same"  # private here
        done = self._adopt(line, _version(line, when(line["at"])), local)
        return done if _hash(held.record) == _hash(line) else self._later(line, held)

    def _write(self, listed: dict, held: _Held | None, clash: bool = False) -> str:
        line = self.bodies.get(listed["sid"]) if self.kind.heavy else listed
        if line is None:
            return "same"  # gone there between the list and the asking
        if held is None and (met := self._met(line)) is not None:
            return met
        if (values := self._values(line)) is None:
            return "same"
        before = self.kind.words(held.row) if held else ""
        if clash and held:
            self._keep(held, line)
        row = self._put(line, values, held.row if held else None, bool(held))
        if held is None:
            self.marks.append((self.kind.name, line["sid"], row.id, iso(row.created_at)))
            self.names.landed(self.kind.name, line["sid"], row.id)
        detail = f"the other computer's was later; here it was: {before}" if clash else self.kind.words(row)
        manager.log_action(self.session, "edited" if held else "created", self.kind.name, row.id, detail[:300],
                           payload={"at": line["at"]})
        owned = {k: v for k, v in line.items() if k in self.kind.owns}
        now = {**self.kind.whole(self.session, self.names, row), **owned, **_space_of(row)}
        self.base[line["sid"]] = [_version(line, when(line["at"])), _version(now, when(line["at"]))]
        return "applied"

    def _values(self, line: dict) -> dict[str, Any] | None:
        """The columns this line gives, or None for one that cannot land."""
        owner = self.kind.owned_by(self.session, self.names, line)
        space = import_spaces.here(self.session, line)
        if owner is None or (space is not None and space.is_private):
            return None  # its note is not here, or it would hang on something private: read again at the next sync
        try:
            return {**self.kind.values(line), **owner}
        except (ValueError, TypeError, Invalid):  # not something this app can keep
            return None

    def _put(self, line: dict, values: dict[str, Any], row: Any, old: bool) -> Any:
        """The row with these values, made when there is none, and what it keeps in other tables."""
        row = row if old else self.kind.model(created_at=clock.naive_utc(when(line["created_at"])))
        if "space" in line:
            values["workspace_id"] = import_spaces.land(self.session, line)
        values.update(self.kind.placed(self.session, line, values.get("workspace_id", "")))
        values.update(self.kind.changing(row, values) if old else {})
        if hasattr(self.kind.model, "updated_at"):
            values["updated_at"] = clock.naive_utc(when(line["at"]))
        for name, value in values.items():
            setattr(row, name, value)
        if not old:
            self.session.add(row)
        self.session.flush()
        self.kind.arrive(self.session, self.names, row, line)
        self.session.flush()
        if "updated_at" in values:  # what `arrive` wrote may have moved it (`core/changed.py`)
            table = self.kind.model.__table__
            self.session.execute(update(table).where(table.c.id == row.id).values(updated_at=values["updated_at"]))
            set_committed_value(row, "updated_at", values["updated_at"])
        return row

    def _keep(self, held: _Held, theirs: dict[str, Any]) -> None:
        """The words that lose: where the kind keeps them, or as a row of this computer's own."""
        self.kind.lost(self.session, self.names, held.row, theirs)
        spare = self.kind.spare(self.names, held.record, theirs)
        if spare is None:
            return
        line = {**spare, "at": iso(held.at), "created_at": iso(held.row.created_at)}
        owner = self.kind.owned_by(self.session, self.names, line) or {}
        row = self._put(line, {**self.kind.values(line), **owner}, None, False)
        manager.log_action(self.session, "created", self.kind.name, row.id,
                           f"kept as it was here; the other computer changed it later: {self.kind.words(row)}"[:300])


def _in_batches(session: Session, data_dir: Path, apply: _Apply, lines: list[dict], gone: list[dict], twins: dict[str, int]) -> Iterator[str]:  # noqa: PLR0913
    """What became of each line, a commit for every `BATCH` of them."""
    work = [(apply.line, (line, twins)) for line in lines] + [(apply.take_away, (line,)) for line in gone]
    for start in range(0, len(work), BATCH):
        for at in range(start, min(start + BATCH, len(lines)), ASKED):
            apply.ask_for(lines[at:at + ASKED])
        for do, given in work[start:start + BATCH]:
            yield do(*given)
        # Before the commit: a committed row with no mark would go back as this computer's own, a second copy.
        sync_state.save_arrived_many(data_dir, apply.marks)
        apply.marks = []
        session.commit()


def pull(session: Session, data_dir: Path, names: Any, peer: str, answer: object, kind: Kind, link: Any = None) -> dict[str, int]:  # noqa: PLR0913
    """The other computer's rows into this notebook; counts. In the caller's `acting_as` and every space."""
    body, report = _checked(answer), {"applied": 0, "same": 0, "conflicts": 0}
    if body is None:
        return report
    lines, gone = body
    kept = sync_state.peer(data_dir, peer).get("rows")
    kept = kept if isinstance(kept, dict) else {}
    with including_binned(session):
        apply = _Apply(session, names, peer, kind, _landed(data_dir, kind), dict(kept.get(kind.name) or {}), link)
        listed = {x["sid"] for x in lines}
        #: Rows made here that the other computer has never had, by what they say.
        twins = {_hash(held.record): i for i, held in apply.here.held.items()
                 if i not in apply.here.sid and apply.here.named(i) not in listed}
        for done in _in_batches(session, data_dir, apply, lines, gone, twins):
            report[done] += 1
        kind.settled(session, names)
        session.commit()
        base = {sid: was for sid, was in apply.base.items() if sid in listed or apply.here.local(sid) is not None}
    sync_state.save_peer(data_dir, peer, rows={**kept, kind.name: base})
    return report
