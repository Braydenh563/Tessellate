"""What a run worked on, as `[kind, id]` pairs: a note, a document, a board, a
chat, a file, or the report it left (an import's). Only the id is kept. The name is read when a list is drawn
(`api/activity_names.py`), so a renamed note reads by its name now and a private
one is never named while the vault is locked."""

from __future__ import annotations

#: A merged row names its newest few; the count says the rest.
KEEP = 12

#: The pool kinds whose first argument is the id of the one thing they work on.
_JOB_TARGETS = {
    "file-entry": "note", "embed-entry": "note",
    "ocr": "file", "caption": "file", "vision": "file", "vision-pdf": "file",
}


def of_job(kind: str, args: tuple) -> list[list]:
    target = _JOB_TARGETS.get(kind)
    return [[target, args[0]]] if target and args and isinstance(args[0], int) else []


REPORT = "report"


def report(about: list) -> str:
    """The id of the page that says how the run went (`/import/reports/{id}`), or ""."""
    return next((str(target) for kind, target in about if kind == REPORT), "")


def joined(newer: list, older: list) -> list[list]:
    """Both lists' targets, each once, the newer run's first."""
    out: list[list] = []
    for pair in [*newer, *older]:
        if list(pair) not in out:
            out.append(list(pair))
    return out[:KEEP]


def fold(entry: dict, last: dict) -> str:
    """Make `entry` stand for its twin `last` too; returns the id it replaces."""
    entry["count"] = last["count"] + 1
    entry["about"] = joined(entry["about"], last.get("about") or [])
    return last["run_id"]
