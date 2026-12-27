"""An import the app closed in the middle of is finished at the next start.

Measured before this: 3,000 files, the process killed after six seconds, and
the next start held 600 notes. Nothing said the rest were missing, no report
was kept, and the copied files sat in `import-batches/` for a day.

The parts of an import are already staged on disk (`routes_import.BATCH_DIR`),
so `started` writes down beside them how the person asked for it, and
`finish_left` runs the same import again after the first unlock. The writer
leaves out what is already here by its key, so the second run makes only the
rest; `since` (the newest note before the import began) lets its report count
the whole import, not the second half.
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

logger = logging.getLogger("tessellate")

MARK = "started.json"
#: An import that takes the app down with it is not tried at every start.
MAX_TRIES = 2

#: What this start found cut off, for the page: `{label, state, ...}`, state one of waiting, finishing, done, failed.
_left: list[dict] = []
_lock = threading.Lock()


def started(folder: Path, session, asked: dict) -> dict:  # noqa: ANN001
    """Before the first note is written: how to run this batch again."""
    from sqlalchemy import func, select

    from tessellate.core.database import Entry

    #: Every space's newest: an id is one count across them.
    newest = session.connection().scalar(select(func.max(Entry.__table__.c.id))) or 0
    mark = {**asked, "space": session.info.get("workspace_id"), "since": newest, "tries": 0}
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


def finish_left(root: Path, run) -> None:  # noqa: ANN001
    """Run each one again. `run(folder, asked, session)` is the import itself (`routes_import.run_staged`)."""
    for folder, asked in _marked(root):
        _say(folder.name, state="finishing")
        try:
            done = _finish(folder, asked, run)
            _say(folder.name, state="done", report=done["report"], made=done["counts"]["written"])
        except HTTPException as exc:  # worded for a person
            said = exc.detail if isinstance(exc.detail, str) else exc.detail.get("detail", "")
            _say(folder.name, state="failed", why=said)
        except Exception as exc:  # noqa: BLE001  # said on the page; the next one still runs
            from tessellate.core import jobruns

            logger.warning("an import cut off by a quit could not be finished", exc_info=True)
            _say(folder.name, state="failed", why=jobruns.failure_reason(exc))
        shutil.rmtree(folder, ignore_errors=True)


def _finish(folder: Path, asked: dict, run) -> dict:  # noqa: ANN001
    if asked["tries"] >= MAX_TRIES:
        raise HTTPException(status_code=409, detail="It closed the app each time it was tried. Bring the files in a few at a time.")
    asked["tries"] += 1
    (folder / MARK).write_text(json.dumps(asked), encoding="utf-8")
    from tessellate.core.database import Space

    session = deps.get_db().session()
    try:
        space = asked.get("space")
        if space and space != "all":
            row = session.get(Space, space)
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


def with_earlier(session, written: dict, made: list, ids: list[int]) -> list:  # noqa: ANN001
    """What the cut-off run wrote (`ids`) counts, and is searched and filed, with the rest: it had come to neither."""
    from sqlalchemy import select

    from tessellate.core.database import Entry, Reminder

    fresh = {entry.id for entry in made}
    ids = sorted(set(ids) - fresh)
    written["imported"] += len(ids)
    written["already"] -= min(len(ids), written["already"])
    written["ids"] = ids + written["ids"]
    earlier: list = []
    for at in range(0, len(ids), 500):
        some = ids[at : at + 500]
        earlier += session.scalars(select(Entry).where(Entry.id.in_(some)))
        written["reminders"] = [*session.scalars(select(Reminder.id).where(Reminder.entry_id.in_(some))), *(written.get("reminders") or [])]
    return earlier + made
