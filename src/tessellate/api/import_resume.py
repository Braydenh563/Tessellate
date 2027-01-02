"""An import the app closed in the middle of is finished at the next start.

Measured before this: 3,000 files, the process killed after six seconds, and
the next start held 600 notes. Nothing said the rest were missing, no report
was kept, and the copied files sat in `import-batches/` for a day.

The parts of an import are already staged on disk (`routes_import.BATCH_DIR`),
so `started` writes down beside them how the person asked for it, and
`finish_left` runs the same import again after the first unlock. The writer
leaves out what is already here by its key, so the second run makes only the
rest, and the journal of what the first run made (`entry/made_rows.py`, in the
same folder) lets the report count, and its Undo take back, the whole import.
"""

from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from pathlib import Path

from fastapi import HTTPException, Response

from tessellate.core import deps
from tessellate.repo import imports

logger = logging.getLogger("tessellate")

MARK = "started.json"
#: What the import has made so far (`entry/made_rows.py`).
JOURNAL = "made.jsonl"
#: An import that takes the app down with it is not tried at every start.
MAX_TRIES = 2

#: What this start found cut off, for the page: `{label, state, ...}`, state one of waiting, finishing, done, failed.
_left: list[dict] = []
_lock = threading.Lock()


def started(folder: Path, session, asked: dict) -> dict:  # noqa: ANN001
    """Before the first note is written: how to run this batch again."""
    mark = {**asked, "space": session.info.get("workspace_id"), "tries": 0}
    (folder / MARK).write_text(json.dumps(mark), encoding="utf-8")
    return mark


def _marked(root: Path) -> list[tuple[Path, dict]]:
    found = []
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        try:
            found.append((folder, json.loads((folder / MARK).read_text(encoding="utf-8"))))
        except FileNotFoundError:
            continue  # a preview that was never confirmed
        except (OSError, ValueError):
            logger.warning("an import's marker could not be read", exc_info=True)
    return found


def look(root: Path, keep_seconds: float) -> int:
    """At launch, before anything is written: clear what nobody will come back for, and list what was cut off."""
    marked = _marked(root)
    cutoff = time.time() - keep_seconds
    for folder in root.iterdir() if root.is_dir() else []:
        if folder.is_dir() and not (folder / MARK).exists() and folder.stat().st_mtime < cutoff:
            shutil.rmtree(folder, ignore_errors=True)
    with _lock:
        _left[:] = [{"batch": folder.name, "label": asked["label"], "state": "waiting"} for folder, asked in marked]
    return len(marked)


def left() -> list[dict]:
    with _lock:
        return [{key: value for key, value in row.items() if key != "batch"} for row in _left]


def _say(batch: str, **what) -> None:  # noqa: ANN003
    with _lock:
        for row in _left:
            if row["batch"] == batch:
                row.update(what)


def finish_left(root: Path, run, report_of_part) -> None:  # noqa: ANN001
    """Run each one again. `run(folder, asked, session)` is the import itself (`routes_import.run_staged`). One that fails for a
    reason that may pass (a full disk) keeps its files for the next start; one given up leaves the report of what it wrote."""
    for folder, asked in _marked(root):
        _say(folder.name, state="finishing")
        try:
            done = _finish(folder, asked, run)
            _say(folder.name, state="done", report=done["report"], made=done["counts"]["written"])
        except HTTPException as exc:  # worded for a person
            _say(folder.name, state="failed", why=said_of(exc), **given_up(folder, asked, exc, report_of_part))
        except Exception as exc:  # noqa: BLE001  # said on the page; the next one still runs
            from tessellate.core import jobruns

            logger.warning("an import cut off by a quit could not be finished", exc_info=True)
            again = asked["tries"] < MAX_TRIES
            _say(folder.name, state="failed", why=jobruns.failure_reason(exc), **({"again": True} if again else given_up(folder, asked, exc, report_of_part)))
            if again:
                continue
        shutil.rmtree(folder, ignore_errors=True)


def said_of(why: Exception) -> str:
    """Why an import stopped, in words fit for its report: a plain file, and a database error's own text holds the note's words."""
    if isinstance(why, HTTPException):
        return why.detail if isinstance(why.detail, str) else why.detail.get("detail", "")
    return why.strerror if isinstance(why, OSError) and why.strerror else "the import stopped on an error, which the log has"


def given_up(folder: Path, asked: dict, why: Exception, report_of_part) -> dict:  # noqa: ANN001
    """`{"report": id}` of what it had written by then."""
    session = deps.get_db().session()
    try:
        report = kept_part(lambda: report_of_part(folder, asked, session, why))
        return {"report": report} if report else {}
    finally:
        session.close()


def kept_part(make) -> str | None:  # noqa: ANN001
    """The report `make` saves; one that cannot be kept never hides why the import stopped."""
    try:
        return make()
    except Exception:  # noqa: BLE001  # the words are said all the same
        logger.warning("the report of an unfinished import could not be written", exc_info=True)
        return None


def _finish(folder: Path, asked: dict, run) -> dict:  # noqa: ANN001
    if asked["tries"] >= MAX_TRIES:
        raise HTTPException(status_code=409, detail="It closed the app each time it was tried. Bring the files in a few at a time.")
    asked["tries"] += 1
    (folder / MARK).write_text(json.dumps(asked), encoding="utf-8")
    session = deps.get_db().session()
    try:
        space = asked.get("space")
        if space and space != "all":
            row = imports.space(session, space)
            if row is None:
                raise HTTPException(status_code=409, detail="The space it was going into is gone.")
            #: No session has opened it at a launch, so nothing could seal what lands there.
            if row.is_private:
                raise HTTPException(status_code=409, detail="It was going into a private space. Open the space and choose the files again.")
        if space:
            session.info["workspace_id"] = space
        return run(folder, asked, session, Response())
    finally:
        session.close()


def written(folder: Path, asked: dict) -> None:
    """The writer is through: a run cut off after this has only search and filing left."""
    (folder / MARK).write_text(json.dumps({**asked, "written": True}), encoding="utf-8")


def with_earlier(session, written: dict, made: list, rows) -> list:  # noqa: ANN001
    """What the cut-off run wrote (`rows.earlier`) counts, and is searched and filed, with the rest: it had come to neither."""
    earlier = rows.earlier
    notes = imports.by_id(session, "notes", earlier["notes"])
    updated, boards = rows.updated(), [note.id for note in notes if note.is_board]
    #: The second run met each of them as already here; a vault's boards are not counted among its notes.
    came = len(notes) - (len(boards) if "library" in written else 0)
    written["imported"] += came
    written["already"] = max(0, written["already"] - came - (len(updated) - written.get("updated", 0)))
    if "updated" in written:
        written["updated"] = len(updated)
    if "library" in written:
        written["library"] += imports.listed_media(session, earlier["media"])
    written |= {"boards": boards + written["boards"], "ids": rows.ids["notes"], "media": rows.ids["media"], "reminders": rows.ids["reminders"]}
    return notes + made
