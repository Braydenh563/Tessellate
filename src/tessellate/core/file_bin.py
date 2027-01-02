"""Deleted pictures and files, in the bin the notes are in (L-general-4623).

A deleted picture or file was kept for its Undo alone: the toast went, the
page was reloaded, and two weeks later it was dropped with nobody told. The
stash the delete makes (`core/undo_bin.py`) is the bin's own copy now: it is
listed beside the binned notes, kept as long as they are
(`recycle_bin_days`), and gone when the bin is emptied.

What it lists is what this caller may see: another space's file is not
named, nor a private note's file while private notes are locked, nor one
whose note is gone for good, which has nowhere to go back to.
"""

from __future__ import annotations

import importlib
import mimetypes
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock, crypto, undo_bin, vault
from tessellate.core.database import Attachment, Entry, MediaUpload
from tessellate.core.picture_kinds import PICTURES


@dataclass(frozen=True)
class Held:
    """One binned file: `token` is its id in the bin, `path` its bytes there."""

    token: str
    kind: str
    title: str
    size: int
    mime: str | None
    picture: bool
    deleted_at: datetime
    path: Path
    stored: str
    board_only: bool = False


def _title(row: dict, column: str) -> str:
    """The file's own name, unsealed for a caller whose private notes are open."""
    model = MediaUpload if column == "original_name" else Attachment
    return getattr(model, column).type.process_result_value(row.get(column), None) or "File"


def _elsewhere(session: Session, row: dict) -> bool:
    """Whether this Library file belongs to a space this read leaves out."""
    here, home = session.info.get("workspace_id"), row.get("workspace_id") or "default"
    if here and here != "all":
        return home != here
    return any(home in (session.info.get(name) or ()) for name in ("sealed_workspaces", "hidden_workspaces"))


def _shown(session: Session, stash: undo_bin.Stash) -> bool:
    row = stash.payload.get("row") or {}
    if stash.kind == "media":
        if _elsewhere(session, row):
            return False
        if vault.key() is None and (row.get("in_private_note") or crypto.is_encrypted(row.get("original_name") or "")):
            return False
        return session.scalar(select(MediaUpload.id).where(MediaUpload.filename == row.get("filename"))) is None
    private = session.scalar(select(Entry.is_private).where(Entry.id == row.get("entry_id")))
    if private is None or (private and vault.key() is None):
        return False
    return session.scalar(select(Attachment.id).where(Attachment.stored_name == row.get("stored_name"))) is None


def _held(stash: undo_bin.Stash) -> Held:
    row = stash.payload["row"]
    media = stash.kind == "media"
    name = row.get("filename") if media else _title(row, "filename")
    mime = mimetypes.guess_type(name or "")[0] if media else row.get("mime")
    return Held(
        token=stash.token,
        kind=stash.kind,
        title=_title(row, "original_name") if media else name,
        size=int((row.get("size_bytes") if media else row.get("size")) or 0),
        mime=mime,
        picture=Path(name or "").suffix.lower() in PICTURES,
        deleted_at=stash.at,
        path=stash.folder / "file-0",
        stored=(row.get("filename") if media else row.get("stored_name")) or "",
        board_only=bool(row.get("board_only")),
    )


def _stashes(data_dir: Path) -> Iterator[undo_bin.Stash]:
    return (s for s in undo_bin.stashes(data_dir) if s.kind in undo_bin.FILE_KINDS)


def binned(session: Session, data_dir: Path) -> list[Held]:
    """The deleted files this caller may see, newest first."""
    shown = [_held(s) for s in _stashes(data_dir) if _shown(session, s)]
    return sorted(shown, key=lambda held: held.deleted_at, reverse=True)


def one(session: Session, data_dir: Path, token: str) -> Held | None:
    """The binned file `token` names, when this caller may see it."""
    return next((held for held in binned(session, data_dir) if held.token == token), None)


def drop(session: Session, data_dir: Path, tokens: set[str]) -> int:
    """These binned files, gone for good; a map's node for one becomes a topic of its name (L-general-3331)."""
    map_refs = importlib.import_module("tessellate.repo.map_refs")
    gone = [s for s in _stashes(data_dir) if s.token in tokens]
    names = {}
    for stash in gone:
        row = stash.payload.get("row") or {}
        if stash.kind != "media" and row.get("id"):
            private = session.scalar(select(Entry.is_private).where(Entry.id == row.get("entry_id")))
            names[row["id"]] = map_refs.PRIVATE["file"] if private is not False else _title(row, "filename")
    map_refs.let_go(session, "file", names)
    session.commit()
    for stash in gone:
        undo_bin.finish(data_dir, stash.token)
    return len(gone)


def empty(session: Session, data_dir: Path) -> int:
    """Every binned file this caller may see, gone for good. How many went."""
    return drop(session, data_dir, {held.token for held in binned(session, data_dir)})


def purge_expired(session: Session, data_dir: Path, days: int) -> int:
    """Drop files binned more than `days` ago, the rule the bin's notes follow."""
    cutoff = clock.utc() - timedelta(days=days)
    return drop(session, data_dir, {s.token for s in _stashes(data_dir) if s.at < cutoff})


def leave_space(data_dir: Path, space_id: str, move_to: str | None = None) -> None:
    """A space deleted with its contents takes its binned files with it; one
    whose contents moved (`move_to`) sends them along."""
    for stash in list(_stashes(data_dir)):
        row = stash.payload.get("row") or {}
        if (row.get("workspace_id") or "default") != space_id:
            continue
        if move_to is None:
            undo_bin.finish(data_dir, stash.token)
        else:
            row["workspace_id"] = move_to
            undo_bin.rewrite(stash)
