"""A vault's canvases and loose files, made once its notes are (`entry/vault_import.py` reads them).

A canvas becomes a board: its notes are this notebook's own notes, its words text boxes, its groups frames, its pictures
pictures and its arrows connectors. A file no note points at goes to the Library, by the Library's own upload route, so
an import never keeps a file an upload would refuse: the refusal is the reason the report gives.
"""

from __future__ import annotations

import io
import json
import posixpath
from typing import BinaryIO, Callable

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from tessellate.api import media_kinds, routes_files, vault_bin
from tessellate.core import events, zipread
from tessellate.core.database import Entry, MediaUpload, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.picture_kinds import DRAWN
from tessellate.entry import app_import, import_bin, manager, vault_import
from tessellate.entry.import_folders import folders_of, kept_folder
from tessellate.repo import imports
from tessellate.repo import uploads as uploads_repo
from tessellate.repo import whiteboard as whiteboard_repo

#: Why a loose file is not in the notebook when the person left the switch off.
LEFT = "no note points at it, so it stayed in the folder"
#: How many loose files the preview names.
NAMED = 8


def preview(session: Session, source: str, extra: dict) -> dict:
    """The boards as rows of the preview's list, and how many loose files there are."""
    boards = extra.get("boards") or []
    here = app_import._already_here(session, [app_import.source_key(source, board["key"]) for board in boards])  # noqa: SLF001
    rows = [{"key": board["key"], "title": board["title"], "snippet": "", "path": board["key"], "tags": [], "folder": "", "board": True,
             "items": len(board["shapes"]), "already": app_import.source_key(source, board["key"]) in here, "files": 0, "missing": 0} for board in boards]
    called = extra.get("called") or {}
    files = [(posixpath.basename(called.get(name, name)), data) for name, data in extra.get("loose") or []]
    #: One filed already is passed over by the run, so it is not counted as coming: "Import 1 file" then brought in none.
    loose = [name for name, data in files if _held(session, name, len(data)) is None]  # type: ignore[arg-type]
    #: What the Library's upload refuses whatever is in it: named before the press, not only in the report after it.
    refused = [name for name in loose if posixpath.splitext(name)[1].lower() in media_kinds.UNSHOWN_PICTURES]
    return {"rows": rows, "loose": len(loose) - len(refused), "loose_names": [name for name in loose if name not in refused][:NAMED],
            "loose_here": len(files) - len(loose), "refused": refused[:NAMED], "boards": len(boards)}


def leave_out(extra: dict, left_out: set[str]) -> None:
    """The boards the person unticked stay out."""
    extra["boards"] = [board for board in extra.get("boards") or [] if board["key"] not in left_out]


def write(session: Session, source: str, extra: dict, skipped: list[str], written: dict, *, loose: bool, folders: bool,
          cut: list[int] | tuple = ()) -> None:
    """The rows, told in `written`: `library` (files filed), `media` (their ids, which Undo takes out), `boards` (ids of the
    boards made). Nothing for another app's export, or once the import was stopped.
    `cut`: the last note of a run the app was closed on: a board among them is drawn again, as it may be half drawn."""
    if source != "obsidian" or written.get("stopped"):
        return
    binned = vault_bin.BinnedFiles(session)
    kept = _write_loose(session, extra, skipped, folders, binned) if loose else []
    if not loose:
        skipped += [f"{name}: {LEFT}" for name, _ in extra.get("loose") or []]
    boards = _write_boards(session, source, extra, skipped, set(cut), binned)
    written |= {"library": len(kept), "media": kept, "boards": boards, "ids": written["ids"] + boards}


# --- loose files ---------------------------------------------------------------------


def _held(session: Session, name: str, size: int) -> MediaUpload | None:
    """The Library's file of this name and size, so the same vault again files nothing twice."""
    return next((row for row in uploads_repo.of_size(session, size) if row.original_name == name and not row.board_only), None)


def _handle(data: object) -> BinaryIO:
    if isinstance(data, bytes):
        return io.BytesIO(data)
    return _Steps(zipread.steps(data))  # type: ignore[arg-type,return-value]


class _Steps(io.RawIOBase):
    """A file read a step at a time: one in a zip or waiting on disk is never held whole."""

    def __init__(self, steps) -> None:  # noqa: ANN001
        self._steps, self._left = steps, b""

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        while size < 0 or len(self._left) < size:
            step = next(self._steps, None)
            if step is None:
                size = len(self._left)
                break
            self._left += step
        out, self._left = self._left[:size], self._left[size:]
        return out


def _upload(session: Session, name: str, data: object, *, board: bool) -> dict:
    file = UploadFile(file=_handle(data), filename=posixpath.basename(name))
    return routes_files.upload_media(file, direct=not board, board=board, pasted=False, trust_svg=False, private=False, session=session)


def _write_loose(session: Session, extra: dict, skipped: list[str], folders: bool, binned: vault_bin.BinnedFiles) -> list[int]:
    files, called = extra.get("loose") or [], extra.get("called") or {}
    kept: list[int] = []
    under = folders_of([name for name, _ in files])
    for name, data in files:
        if _held(session, posixpath.basename(called.get(name, name)), len(data)) is not None:  # type: ignore[arg-type]
            continue
        file_id = binned.same(posixpath.basename(called.get(name, name)), data)
        try:
            file_id = file_id or _upload(session, called.get(name, name), data, board=False)["id"]
        except HTTPException as exc:
            skipped.append(f"{name}: {exc.detail}")
            continue
        kept.append(file_id)
        folder = kept_folder(under.get(name), of_file=True) if folders and name not in called else ""
        if folder:
            imports.refile_upload(session, file_id, manager.get_or_create_category(session, folder).id)
            session.commit()
    return kept


# --- canvases ------------------------------------------------------------------------


def _file_shape(source: str, found: str | None, ids: dict, files: dict[str, object]) -> tuple[str, object]:
    note = ids.get(app_import.source_key(source, found)) if found else None
    return ("note", note) if note is not None else ("file", found if found in files else None)


def _write_boards(session: Session, source: str, extra: dict, skipped: list[str], cut: set[int],
                  binned: vault_bin.BinnedFiles) -> list[int]:
    boards = extra.get("boards") or []
    files: dict[str, object] = extra.get("files") or {}
    keys = {board["key"]: app_import.source_key(source, board["key"]) for board in boards}
    here = app_import._already_here(session, list(keys.values()))  # noqa: SLF001
    pages = extra.get("pages") or []
    ids = app_import._already_here(session, [app_import.source_key(source, page) for page in pages])  # noqa: SLF001
    names = vault_import.index([*pages, *files])
    waiting = import_bin.Waiting(session, boards=True)
    made: list[int] = []

    def file_shape(shape: dict) -> tuple[str, object]:
        return _file_shape(source, vault_import.find(shape["words"], names), ids, files)

    for board in boards:
        found = here.get(keys[board["key"]])
        if found is not None and found not in cut:
            continue
        shown = _notes_on(board, file_shape)
        back = vault_bin.board_back(session, waiting.rows(keys[board["key"]]), board, shown, binned)  # type: ignore[arg-type]
        if back is not None:
            session.commit()
            made.append(back.id)
            continue
        entry = _drawn(session, found, board, keys[board["key"]])
        rows = _hang(session, entry.id, board, file_shape, extra, skipped)
        for line in board["lines"]:
            _connect(session, entry.id, line, rows)
        events.record(session, "created", "board", entry.id, board["title"][:80], payload={"after": {"title": board["title"], "type": "board"}})
        session.commit()
        if found is None:
            made.append(entry.id)
    return made


def _notes_on(board: dict, file_shape: Callable[[dict], tuple[str, object]]) -> list:
    places = (file_shape(shape) for shape in board["shapes"] if shape["kind"] == "file")
    return [note for what, note in places if what == "note"]


def _drawn(session: Session, found: int | None, board: dict, key: str) -> Entry:
    """The board to draw on: a new one, or the one an import that was cut off had begun, cleared."""
    if found is not None:
        return imports.cleared_board(session, found)
    return whiteboard_repo.add_row(session, Entry(content=f"# {board['title'][:100]}", is_board=True, source_path=key))


def _hang(session: Session, board_id: int, board: dict, file_shape: Callable[[dict], tuple[str, object]], extra: dict, skipped: list[str]) -> dict:
    """Each shape's row, by its id in the canvas: `("node" or "object", the row)`."""
    rows: dict[str, tuple[str, object]] = {}
    for z, shape in enumerate(board["shapes"]):
        place = {key: shape[key] for key in ("x", "y", "width", "height")}
        kind, data = shape["kind"], None
        if kind == "file":
            what, found = file_shape(shape)
            if what == "note":
                row = WhiteboardNode(board_id=board_id, entry_id=found, z=z, **place)
                whiteboard_repo.add_rows(session, [row])
                rows[shape["id"]] = ("node", row)
                continue
            kind, data = _file_box(session, shape["words"], found, extra, board["key"], skipped)
        elif kind == "frame":
            data = {"content": shape["words"]}
        else:
            kind, data = "text", {"content": shape["words"], "md": True}
        if shape["colour"] and kind == "frame":
            data["border_color"] = shape["colour"]
        elif shape["colour"] and kind == "text":
            data |= {"bg": shape["colour"], "bg_alpha": 0.15, "border_color": shape["colour"]}
        row = WhiteboardObject(board_id=board_id, kind=kind, data=json.dumps(data), z=z, **place)
        whiteboard_repo.add_rows(session, [row])
        rows[shape["id"]] = ("object", row)
    session.flush()
    return rows


def _file_box(session: Session, named: str, found: object, extra: dict, canvas: str, skipped: list[str]) -> tuple[str, dict]:
    """A picture as a picture; any other file as words: the link a page would use for it."""
    named = (extra.get("called") or {}).get(found, named)
    stem, suffix = posixpath.splitext(posixpath.basename(named))
    words = {"content": f"[[{stem if suffix.lower() in app_import.NOTE_SUFFIXES else posixpath.basename(named)}]]", "md": True}
    if found is None:
        skipped.append(f"{canvas}: it shows {named}, which is not in the vault")
        return "text", words
    try:
        made = _upload(session, named, extra["files"][found], board=suffix.lower() in DRAWN)
    except HTTPException as exc:
        skipped.append(f"{found}: {exc.detail}")
        return "text", words
    if suffix.lower() in DRAWN:
        return "image", {"url": made["url"], "alt": stem[:200]}
    return "text", {"content": f"[{posixpath.basename(named)}]({made['url']})", "md": True}


def _anchors(line: dict, start: object, end: object) -> dict:
    """The sides the canvas names; a side it leaves out faces the other box."""
    across = (end.x + (end.width or 0) / 2) - (start.x + (start.width or 0) / 2)  # type: ignore[attr-defined]
    down = (end.y + (end.height or 0) / 2) - (start.y + (start.height or 0) / 2)  # type: ignore[attr-defined]
    facing = (("right", "left") if across >= 0 else ("left", "right")) if abs(across) >= abs(down) else (("bottom", "top") if down >= 0 else ("top", "bottom"))
    sides = (line["from_side"] or facing[0], line["to_side"] or facing[1])
    return {key: dict(zip(("x", "y"), vault_import.SIDES[side])) for key, side in zip(("sourceAnchor", "targetAnchor"), sides)}


def _connect(session: Session, board_id: int, line: dict, rows: dict) -> None:
    if line["from"] not in rows or line["to"] not in rows:
        return
    (from_kind, start), (to_kind, end) = rows[line["from"]], rows[line["to"]]
    data = {"type": "link-straight", "color": line["colour"] or vault_import.LINE_COLOUR, "width": 2, "sourceId": start.id, "sourceKind": from_kind,
            "targetId": end.id, "targetKind": to_kind, **_anchors(line, start, end)}
    data |= {cap: "arrow" for cap, on in (("startCap", line["from_arrow"]), ("endCap", line["to_arrow"])) if on}
    if line["label"]:
        data["label"] = line["label"]
    whiteboard_repo.add_rows(session, [WhiteboardSketch(board_id=board_id, data=json.dumps(data), z=0)])
