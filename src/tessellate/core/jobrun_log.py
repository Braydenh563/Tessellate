"""The Activity History's store across restarts (`JobRunLog`), split out of
`jobruns.py` for its file size cap. `jobruns` resolves the database and
passes it in; nothing here raises, since the ring still holds every run."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

#: What the History tab keeps across restarts (`JobRunLog`): the newest rows
#: and nothing older than the days, by the person's own clock.
KEEP_ROWS = 500
KEEP_DAYS = 30


def logged_now() -> datetime:
    """Now on the person's own clock, naive: what `JobRunLog.logged_at` holds."""
    from tessellate.core import config

    return config.loaded_user_now().replace(tzinfo=None)


def persist(entry: dict, replaced: str, db, clip, keep_rows: int = KEEP_ROWS, keep_days: int = KEEP_DAYS, quotes: bool = False) -> None:  # noqa: ANN001
    """Write one finished run to `job_run_log` and prune it. `replaced` is the
    run id a merged row stands in for. Never raises: the ring still has it.
    `quotes`: the title quotes the person's question (a chat run), so it is
    stored as a question is (`question_seal.seal`, L-general-960)."""
    if db is None:
        return
    try:
        from sqlalchemy import delete, func, select

        from tessellate.core import question_seal
        from tessellate.core.database import JobRunLog

        now = logged_now()
        with db.session() as session:
            words = {part: clip(entry[part]) for part in ("title", "label", "detail")}
            lines = entry["lines"]
            if quotes:
                hidden = {"title": question_seal.TURN_HIDDEN, "label": question_seal.TURN_HIDDEN, "detail": ""}
                words = {part: question_seal.seal(session, said, hidden[part]) for part, said in words.items()}
                lines = question_seal.seal_rows(session, lines)
            if replaced:
                session.execute(delete(JobRunLog).where(JobRunLog.run_id == replaced))
            session.merge(
                JobRunLog(
                    run_id=entry["run_id"], kind=entry["kind"], title=words["title"],
                    label=words["label"], origin=entry["origin"], why=clip(entry["why"]),
                    outcome=entry["outcome"], detail=words["detail"], started=entry["started"],
                    ended=entry["ended"], duration_ms=entry["duration_ms"], count=entry["count"],
                    lines=lines, about=entry["about"], logged_at=now,
                )
            )
            session.flush()
            session.execute(delete(JobRunLog).where(JobRunLog.logged_at < now - timedelta(days=keep_days)))
            if session.scalar(select(func.count()).select_from(JobRunLog)) > keep_rows:
                keep = select(JobRunLog.run_id).order_by(JobRunLog.ended.desc()).limit(keep_rows)
                session.execute(delete(JobRunLog).where(JobRunLog.run_id.not_in(keep)))
            session.commit()
    except Exception:  # noqa: BLE001  # the history is a convenience, never a reason to fail a run
        logger.debug("could not keep the run history", exc_info=True)


def link(run_id: str, about: list, db) -> None:  # noqa: ANN001
    """Store what a finished run turned out to be about (`run_chat.saved`)."""
    if db is None:
        return
    try:
        from tessellate.core.database import JobRunLog

        with db.session() as session:
            row = session.get(JobRunLog, run_id)
            if row is not None:
                row.about = about
                session.commit()
    except Exception:  # noqa: BLE001
        logger.debug("could not link a run", exc_info=True)


def forget(db) -> None:  # noqa: ANN001
    if db is None:
        return
    try:
        from sqlalchemy import delete

        from tessellate.core.database import JobRunLog

        with db.session() as session:
            session.execute(delete(JobRunLog))
            session.commit()
    except Exception:  # noqa: BLE001
        logger.debug("could not clear the run history", exc_info=True)


def stored(limit: int, db, seen: set) -> list[dict]:  # noqa: ANN001
    """The stored runs newest first, but those in `seen` (the ring holds a fresher copy)."""
    found: list[dict] = []
    if db is not None:
        try:
            from sqlalchemy import select

            from tessellate.core import question_seal
            from tessellate.core.database import JobRunLog

            with db.session() as session:
                hiding = question_seal.hiding(session)
                rows = session.scalars(select(JobRunLog).order_by(JobRunLog.ended.desc()).limit(limit))
                for row in rows:
                    if row.run_id in seen:
                        continue
                    #: A plain quote an older version kept reads as hidden until the sweep seals it.
                    hide = hiding and row.kind == question_seal.CHAT_RUN_KIND and " '" in (row.title or "")
                    found.append(
                        {
                            "run_id": row.run_id, "kind": row.kind, "name": "",
                            "label": question_seal.TURN_HIDDEN if hide else row.label,
                            "title": question_seal.TURN_HIDDEN if hide else row.title, "origin": row.origin, "why": row.why,
                            "outcome": row.outcome, "detail": "" if hide else row.detail, "started": row.started,
                            "ended": row.ended, "duration_ms": row.duration_ms,
                            "lines": [] if hide else list(row.lines or []), "count": row.count, "about": list(row.about or []),
                        }
                    )
        except Exception:  # noqa: BLE001
            logger.debug("could not read the run history", exc_info=True)
    return found


_last: dict[tuple[str, str], str] = {}


def level(kind: str, title: object, word: str = "") -> int:
    """INFO the first time a run is seen and when its outcome changes, DEBUG
    for a repeat, so a job that runs every minute logs once (audit 1206 #7).
    `word` is "" for a start."""
    key = (kind, str(title))
    if not word:
        return logging.INFO if key not in _last else logging.DEBUG
    changed = _last.get(key) != word
    if len(_last) > 200:
        _last.clear()
    _last[key] = word
    return logging.INFO if changed or word == "failed" else logging.DEBUG
