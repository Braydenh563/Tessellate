"""The bytes behind the rows that are files (the Library's own and recordings), after every word is in (L-general-4797).

A row says which file it is; this asks for each file that is not here, in pieces, so a long recording never holds the
words up and one cut off half way carries on where it stopped. A file is known by its hash: one that is here already
under another name is copied, not sent, and one that does not match what was promised is thrown away.

One sync brings at most `BUDGET`, the Library's files first and small ones before large; the rest come with the next,
and until then the Settings line says how many (`sync_left`) and "Check my notebook" does not call them lost.

Only what may leave is served: the row must be one the other computer is told of (`sync_rows.leaving`), and its bytes
plain on disk, so a private note's picture is never sent even while a mark on its row is missing.
"""

from __future__ import annotations

import os
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any, NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import (
    file_hash,
    paths,
    picture_kinds,
    recordings,
    sealed_files,
    sync_state,
    vault,
)
from tessellate.entry import private_files, sync_kinds, sync_rows

#: One question's answer: small enough for the 30 seconds a slow home network gets.
PIECE = 4 * 1024 * 1024
#: What one sync brings: the button is waited for, and the next one carries on.
BUDGET = 256 * 1024 * 1024
#: Room left on the disk for everything else the app writes.
SPARE_ROOM = 512 * 1024 * 1024
PARTS = "sync-files"
KINDS = {kind.name: kind for kind in sync_kinds.KINDS if kind.folder}


def _path(data_dir: Path, kind: Any, row: Any) -> Path:
    return paths.contained(data_dir / kind.folder, row.filename)


# --- what this computer gives ----------------------------------------------------


def _row(session: Session, data_dir: Path, names: Any, sid: str) -> tuple[Any, Path] | None:
    """The row `media|<sid>` names and where its bytes are, when they may leave."""
    name, _, rest = sid.partition("|")
    kind = KINDS.get(name)
    row = sync_rows.leaving(session, data_dir, names, kind, rest) if kind and rest else None
    if row is None:
        return None
    path = _path(data_dir, kind, row)
    return (row, path) if path.is_file() and sealed_files.plain_file(path) else None


def facts(session: Session, data_dir: Path, names: Any, sids: list[str]) -> list[dict[str, Any]]:
    """What each asked file is: its hash and its size. In the caller's every space."""
    found = [(sid, _row(session, data_dir, names, sid)) for sid in sids]
    return [{"kind": "bytes", "sid": sid, "sha1": file_hash.sha1(held[1]), "size": held[1].stat().st_size} for sid, held in found if held]


def piece(session: Session, data_dir: Path, names: Any, sid: str) -> bytes | None:
    """`media|<sid>|<offset>`: the bytes from there on, at most `PIECE` of them."""
    whole, _, offset = sid.rpartition("|")
    found = _row(session, data_dir, names, whole) if offset.isdigit() and len(offset) < 16 else None
    if found is None:
        return None
    with found[1].open("rb") as fh:
        fh.seek(int(offset))
        return fh.read(PIECE)


# --- what it takes ---------------------------------------------------------------


class _Missing(NamedTuple):
    kind: Any
    row: Any
    sid: str
    path: Path


def _missing(session: Session, data_dir: Path, names: Any, answer: dict) -> list[_Missing]:
    """The files the other computer lists that are not on this disk, small ones first in each kind."""
    out = []
    for kind in KINDS.values():
        listed = {x["sid"] for x in (answer.get(kind.name) or {}).get("rows") or []}
        rows = [_Missing(kind, row, names.of(kind.name, row.id), _path(data_dir, kind, row))
                for row in session.scalars(select(kind.model)) if kind.ready(row)]
        out += sorted((m for m in rows if m.sid in listed and not m.path.exists()), key=lambda m: (m.row.size_bytes or 0, m.row.id))
    return out


def _here(data_dir: Path) -> dict[int, list[Path]]:
    """Every file of this notebook by its size: one of the same size may be the very one."""
    out: dict[int, list[Path]] = defaultdict(list)
    for folder in ("media", "recordings", "uploads"):
        for path in (data_dir / folder).glob("*"):
            if path.is_file():
                out[path.stat().st_size].append(path)
    return out


class _Fetch:
    def __init__(self, session: Session, data_dir: Path, names: Any, link: Any) -> None:
        self.session, self.data_dir, self.names, self.link = session, data_dir, names, link
        self.parts = data_dir / PARTS
        self.left = BUDGET
        self.here = _here(data_dir)
        self.landed: list[Any] = []

    def take(self, want: _Missing, sha1: str, size: int) -> None:
        """The file put where its row says, whole or not at all."""
        private = bool(getattr(want.row, "in_private_note", False)) or sealed_files.wanted(self.session, want.row.workspace_id)
        if private and vault.key() is None:
            return  # nothing can be sealed while the notebook is locked
        part = self.parts / f"{sha1}.part"
        copy = next((p for p in self.here.get(size, []) if sealed_files.plain_file(p) and file_hash.sha1(p) == sha1), None)
        if copy is not None:
            shutil.copyfile(copy, part)
        elif not self._bring(f"{want.kind.name}|{want.sid}", part, size):
            return
        if part.stat().st_size != size or file_hash.sha1(part) != sha1 or not self._fits(want, part):
            part.unlink()
            return
        want.path.parent.mkdir(parents=True, exist_ok=True)
        if private:
            sealed_files.seal(part)
        os.replace(part, want.path)
        if not private:
            self.here[size].append(want.path)
        self.landed.append(want.row)

    def _bring(self, sid: str, part: Path, size: int) -> bool:
        """The rest of the file into `part`; False when this sync has brought enough, or the disk is full."""
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink()
            have = 0
        while have < size:
            if self.left <= 0 or shutil.disk_usage(self.parts).free < size - have + SPARE_ROOM:
                return False
            data = self.link.file(f"{sid}|{have}", self.names.device)
            if not data or len(data) > size - have:
                return False
            with part.open("ab") as fh:
                fh.write(data)
            have += len(data)
            self.left -= len(data)
        if not part.exists():
            part.touch()
        return True

    @staticmethod
    def _fits(want: _Missing, part: Path) -> bool:
        """A sound has to be one: its name and its row are the other computer's word for it."""
        with part.open("rb") as fh:
            return want.kind.name != "recording" or recordings.matches(want.row.mime, fh.read(64))


def pull(session: Session, data_dir: Path, names: Any, link: Any, answer: dict) -> None:
    """Bring the files that are not here; `sync_state` keeps which are still to come. In the caller's every space."""
    want = _missing(session, data_dir, names, answer)
    _save_coming(data_dir, link.name, want)
    if not want:
        shutil.rmtree(data_dir / PARTS, ignore_errors=True)
        return
    fetch = _Fetch(session, data_dir, names, link)
    fetch.parts.mkdir(mode=0o700, exist_ok=True)
    try:
        for start in range(0, len(want), sync_rows.ASKED):
            batch = want[start:start + sync_rows.ASKED]
            asked = [f"{m.kind.name}|{m.sid}" for m in batch]
            found = {x["sid"]: x for x in link.items("bytes", asked, names.device) if isinstance(x, dict) and x.get("sid") in asked}
            for sid, m in zip(asked, batch, strict=True):
                if _said(found.get(sid)):
                    fetch.take(m, found[sid]["sha1"], found[sid]["size"])
    finally:  # cut off half way, what came is still said to be here
        _save_coming(data_dir, link.name, [m for m in want if not m.path.exists()])
        private_files.read_after_commit(session, [row for row in fetch.landed if _is_picture(row)])
        session.commit()


def _is_picture(row: Any) -> bool:
    return Path(row.filename).suffix.lower() in picture_kinds.MEDIA


def _said(found: dict | None) -> bool:
    """A hash names a file here, so it has to be one."""
    return (found is not None and isinstance(found.get("sha1"), str) and len(found["sha1"]) == 40 and found["sha1"].isalnum()
            and type(found.get("size")) is int and found["size"] >= 0)


def _save_coming(data_dir: Path, peer: str, rows: list[_Missing]) -> None:
    out: dict[str, list[int]] = {}
    for m in rows:
        out.setdefault(m.kind.name, []).append(m.row.id)
    if out != (sync_state.peer(data_dir, peer).get("coming") or {}):
        sync_state.save_peer(data_dir, peer, coming=out)
