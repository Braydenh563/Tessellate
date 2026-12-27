"""A vault's boards and loose files that wait in the Bin: the import after an Undo brings those back, not copies of them
(`entry/import_bin.py` does its notes)."""

from __future__ import annotations

import json
import re
from collections import Counter
from functools import cached_property

from sqlalchemy.orm import Session

from tessellate.api import routes_files
from tessellate.api.routes_bin import asked
from tessellate.core import deps, file_bin, sealed_files, zipread
from tessellate.core.database import Entry
from tessellate.repo import content, uploads as uploads_repo, whiteboard as board_repo

_MEDIA = re.compile(r"/media/([\w.-]+)")


class BinnedFiles:
    """The Library's files in the Bin, read once for a whole import."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @cached_property
    def _held(self) -> list[file_bin.Held]:
        return [held for held in file_bin.binned(self._session, deps.get_config().data_dir) if held.kind == "media"]

    def _back(self, held: file_bin.Held) -> int | None:
        self._held.remove(held)
        found = asked(routes_files.restore_media, routes_files.RestoreBody(token=held.token), session=self._session)
        return None if found is None else found.id

    def same(self, name: str, data: object) -> int | None:
        """The one of this name that holds exactly these bytes, back in the Library: its id."""
        for held in self._held:
            if held.title == name and held.size == len(data) and not held.board_only and _alike(held, data):  # type: ignore[arg-type]
                return self._back(held)
        return None

    def named(self, stored: set[str]) -> bool:
        """The files kept under these names, those in the Bin brought back. Whether all of them are here now."""
        gone = stored - {row.filename for row in uploads_repo.by_filenames(self._session, stored)}
        held = {one.stored: one for one in self._held if one.stored in gone}
        return gone == set(held) and all(self._back(one) is not None for one in held.values())


def _alike(held: file_bin.Held, data: object) -> bool:
    try:
        return sealed_files.read(held.path) == b"".join(zipread.steps(data))  # type: ignore[arg-type]
    except (OSError, ValueError):
        return False


def board_back(session: Session, binned: list[Entry], board: dict, notes: list[int], files: BinnedFiles) -> Entry | None:
    """The one of these that still is this canvas, out of the Bin with its pictures; `notes`: those it shows. One drawn on
    since, or that shows a note not here now, stays where it is."""
    for entry in binned:
        if _is_canvas(session, entry.id, board, notes) and files.named(_shown(session, entry.id)):
            content.restore(session, "board", entry.id)
            return entry
    return None


def _shown(session: Session, board_id: int) -> set[str]:
    return {name for row in board_repo.board_objects(session, board_id) for name in _MEDIA.findall(row.data or "")}


def _is_canvas(session: Session, board_id: int, board: dict, notes: list[int]) -> bool:
    cards, objects = board_repo.board_nodes(session, board_id), board_repo.board_objects(session, board_id)
    drawn = Counter((row.x, row.y, row.width, row.height) for row in [*cards, *objects])
    if drawn != Counter((shape["x"], shape["y"], shape["width"], shape["height"]) for shape in board["shapes"]):
        return False
    said = Counter(json.loads(row.data or "{}").get("content") for row in objects)
    ids = {shape["id"] for shape in board["shapes"]}
    lines = sum(line["from"] in ids and line["to"] in ids for line in board["lines"])
    return (not Counter(shape["words"] for shape in board["shapes"] if shape["kind"] != "file") - said
            and sorted(card.entry_id for card in cards) == sorted(notes) and len(board_repo.sketches_by_id(session, board_id)) == lines)
