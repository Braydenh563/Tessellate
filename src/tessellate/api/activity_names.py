"""The words an Activity row is drawn with: what the run worked on by name, who
asked for it, the line repeated housekeeping folds into, and Try again's route.

The names are read here, at each request, never stored with the run. A private
note reads "A private note" while the vault is locked, and its row then says
neither where it was filed nor what the run logged."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core import question_seal
from tessellate.core.passes import PASS_KINDS
from tessellate.entry import manager, manager_text, private_space
from tessellate.repo import run_targets

#: The app keeping itself in order: one day's runs of a kind are one line.
HOUSEKEEPING = {
    "embed-entry": "Kept search up to date",
    "embeddings-backfill": "Kept search up to date",
    "embed-warm": "Got search ready",
    "warm": "Warmed up",
    "warm-filing": "Warmed up",
    "model-info": "Looked up a model",
    "maintenance": "Did its housekeeping",
    "redate": "Read the dates in notes",
    "resurface": "Picked notes to bring back",
}


def _note(session: Session, entry) -> dict:  # noqa: ANN001
    kind = "board" if entry.is_board else "note"
    if manager.note_is_sealed(entry.is_private):
        return {"kind": kind, "id": None, "name": f"A private {kind}", "sealed": True}
    name = manager_text.display_title(manager_text.readable_content(entry) or "")
    return {"kind": kind, "id": None if entry.deleted_at else entry.id, "name": name, "sealed": False}


def _document(session: Session, document) -> dict:  # noqa: ANN001
    hidden = document.is_private and manager.note_is_sealed(True)
    name = private_space.visible_title(session, document) if hidden else document.title
    return {"kind": "document", "id": None if hidden or document.deleted_at else document.id, "name": name, "sealed": hidden}


def _chat(session: Session, chat) -> dict:  # noqa: ANN001
    return {"kind": "chat", "id": chat.id, "name": chat.title, "sealed": question_seal.hiding(session)}


def _file(session: Session, upload) -> dict:  # noqa: ANN001
    return {"kind": "file", "id": upload.id, "name": upload.original_name, "sealed": False}


_READERS = {"note": _note, "board": _note, "document": _document, "chat": _chat, "file": _file}


def _named(session: Session, rows: list[dict]) -> dict[tuple, dict]:
    """Every target the rows hold, read once per kind; one that is gone, or is
    in another space, is left out."""
    wanted: dict[str, set] = {}
    for row in rows:
        for kind, target in row.get("about") or []:
            wanted.setdefault(kind, set()).add(target)
    found = {}
    for kind, ids in wanted.items():
        for item in run_targets.by_kind(session, kind, ids):
            found[(kind, item.id)] = _READERS[kind](session, item)
    return found


def _retry(row: dict) -> str:
    """The route Try again posts to for a failed run, or "" where none can."""
    if row.get("outcome") != "failed":
        return ""
    if row["kind"] in PASS_KINDS:
        return f"/jobs/passes/{row['kind']}/run"
    if row["kind"] == "reindex":
        return "/reindex"
    note = next((a["id"] for a in row["about"] if a["kind"] == "note" and a["id"]), None)
    return f"/entries/{note}/reevaluate" if note and row["kind"] in ("filing", "file-entry") else ""


def dressed(session: Session, db, rows: list[dict]) -> list[dict]:  # noqa: ANN001
    """`rows` as the panel may show them to this caller now."""
    names = _named(session, rows)
    for row in question_seal.hide_runs(db, rows):
        about = [names[tuple(pair)] for pair in row.get("about") or [] if tuple(pair) in names]
        if any(item["sealed"] for item in about):
            row.update({part: "" for part in ("result", "detail") if part in row})
            if "lines" in row:
                row["lines"] = []
        row["about"] = [{key: item[key] for key in ("kind", "id", "name")} for item in about]
        row["fold"] = HOUSEKEEPING.get(row["kind"], "") if row.get("outcome") == "completed" else ""
        row["retry"] = _retry(row)
    return rows
