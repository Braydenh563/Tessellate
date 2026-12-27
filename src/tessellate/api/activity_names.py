"""The words an Activity row is drawn with: what the run worked on by name, who
asked for it, the line repeated housekeeping folds into, and Try again's route.

The names are read here, at each request, never stored with the run. A private
note reads "A private note" while the vault is locked, and its row then says
neither where it was filed nor what the run logged. So does the row of a chat
while the app hides questions, and of anything this caller cannot see."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core import question_seal, run_about
from tessellate.core.passes import PASS_KINDS
from tessellate.entry import manager, manager_text, private_space
from tessellate.repo import run_targets

#: The app keeping itself in order: one day's runs of a kind are one line.
HOUSEKEEPING = {
    "embed-entry": "Kept search up to date",
    "embeddings-backfill": "Kept search up to date",
    "embed-documents": "Kept search up to date",
    "embed-warm": "Got search ready",
    "warm": "Warmed up",
    "warm-filing": "Warmed up",
    "model-info": "Looked up a model",
    "maintenance": "Did its housekeeping",
    "clear-copies": "Cleared old copies of private text",
    "redate": "Read the dates in notes",
    "resurface": "Picked notes to bring back",
}


def _note(session: Session, entry) -> dict:  # noqa: ANN001
    kind = "board" if entry.is_board else "note"
    if manager.note_is_sealed(entry.is_private):
        return {"kind": kind, "id": None, "name": f"A private {kind}", "sealed": True}
    name = manager_text.display_title(manager_text.readable_content(entry) or "")
    return {"kind": kind, "id": None if entry.deleted_at else entry.id, "name": name, "sealed": False, "private": entry.is_private}


def _document(session: Session, document) -> dict:  # noqa: ANN001
    hidden = document.is_private and manager.note_is_sealed(True)
    name = private_space.visible_title(session, document) if hidden else document.title
    return {"kind": "document", "id": None if hidden or document.deleted_at else document.id, "name": name, "sealed": hidden}


def _chat(hiding: bool, chat) -> dict:  # noqa: ANN001
    """A chat is titled with its first question, so its title hides when questions do."""
    return {"kind": "chat", "id": chat.id, "name": "A chat" if hiding else chat.title, "sealed": hiding}


def _file(session: Session, upload) -> dict:  # noqa: ANN001
    return {"kind": "file", "id": upload.id, "name": upload.original_name, "sealed": False}


_READERS = {"note": _note, "board": _note, "document": _document, "chat": _chat, "file": _file}


def _things(row: dict) -> list[tuple]:
    return [tuple(pair) for pair in row.get("about") or [] if pair[0] != run_about.REPORT]


def _named(session: Session, rows: list[dict]) -> dict[tuple, dict]:
    """Every target the rows hold, read once per kind; one that is gone, or is
    in another space, is left out."""
    wanted: dict[str, set] = {}
    for row in rows:
        for kind, target in _things(row):
            wanted.setdefault(kind, set()).add(target)
    found = {}
    for kind, ids in wanted.items():
        context = question_seal.hiding(session) if kind == "chat" else session
        for item in run_targets.by_kind(session, kind, ids):
            found[(kind, item.id)] = _READERS[kind](context, item)
    return found


def _retry(row: dict, about: list[dict]) -> str:
    """The route Try again posts to for a failed run, or "" where none can (a private note is never re-read)."""
    if row.get("outcome") != "failed":
        return ""
    if row["kind"] in PASS_KINDS:
        return f"/jobs/passes/{row['kind']}/run"
    if row["kind"] == "reindex":
        return "/reindex"
    note = next((a["id"] for a in about if a["kind"] == "note" and a["id"] and not a["private"]), None)
    return f"/entries/{note}/reevaluate" if note and row["kind"] in ("filing", "file-entry") else ""


def dressed(session: Session, db, rows: list[dict]) -> list[dict]:  # noqa: ANN001
    """`rows` as the panel may show them to this caller now."""
    names = _named(session, rows)
    for row in question_seal.hide_runs(db, rows):
        pairs, row["report"] = _things(row), run_about.report(row.get("about") or [])
        about = [names[pair] for pair in pairs if pair in names]
        if len(about) < len(pairs) or any(item["sealed"] for item in about):
            row.update({part: "" for part in ("result", "detail") if part in row})
            if "lines" in row:
                row["lines"] = []
        row["about"] = [{key: item[key] for key in ("kind", "id", "name")} for item in about]
        row["fold"] = HOUSEKEEPING.get(row["kind"], "") if row.get("outcome") == "completed" else ""
        row["retry"] = _retry(row, about)
    return rows
