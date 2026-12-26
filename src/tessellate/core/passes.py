"""The scheduled passes, run now or stopped by hand (INBOX 713).

The owner: "for a bunch of the background processes like the night shift and
stuff, is it possible to manually run them as well as manually stop or cancel
them when they are running??". Each pass already ran on its own schedule and
already kept a last-run record (`core/jobruns.py`); what was missing was saying
when it runs, starting one now, and stopping one that is going.

- **Schedule** is said in words beside the last run, in Settings, Background
  tasks, Background jobs (`overview`, merged into `GET /jobs/last-runs`).
- **Run now** queues the pass on the job pool as kind `pass` on the `batch`
  lane, deduped on the pass, so pressing twice is one run (`run_now`). The
  autonomous pass keeps its own runner, `autonomous.trigger_now`, which is
  already deduped, and its own master switch.
- **Stop** ends a pass at its next step: the autonomous pass through its own
  cancel, housekeeping between its steps, the embeddings backfill between
  its batches. A pass that is one call with no
  step between (a backup, the fading-notes scores) says it cannot be stopped
  part way, which is the truth `jobs.cancel_kind` tells for the same shape.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from tessellate.core import jobruns

logger = logging.getLogger("tessellate.passes")

#: The scheduled passes, by their `jobruns` kind, in the overview's order.
PASS_KINDS = ("autonomous", "night-shift", "learned-audit", "backup", "resurface", "embeddings-backfill", "maintenance")

#: Passes Stop can end part way, at their next step.
STOPPABLE = frozenset({"autonomous", "backup", "maintenance", "embeddings-backfill", "night-shift", "resurface"})

_lock = threading.Lock()
_running: set[str] = set()
_stop = jobruns.stop_asked


def _label(kind: str) -> str:
    from tessellate.core import jobruns

    return jobruns.KINDS.get(kind, kind)


def schedule(kind: str) -> str:
    """When `kind` runs by itself, in words."""
    from tessellate.core import deps

    config = deps.get_config()
    if kind == "autonomous":
        if not config.get_preference("autonomous_tasks_enabled", False):
            return "Switched off: runs only when switched on below."
        try:
            hours = int(config.get_preference("autonomous_tasks_interval_hours") or 6)
        except (TypeError, ValueError):
            hours = 6
        return f"Every {hours} hour{'' if hours == 1 else 's'} while switched on."
    return {
        "night-shift": "With each autonomous pass, when the night shift is on.",
        "learned-audit": "With each autonomous pass, after the night shift: what it learned is re-read against its notes.",
        "backup": "Once a day, at the start or while the app is open.",
        "resurface": "Once a day, the first time fading notes are shown.",
        "embeddings-backfill": "At each start, once search by meaning is ready.",
        "maintenance": "At each start: the bin's auto-clear, the edit history's tidy and clearing near-duplicate marks to deleted notes.",
    }.get(kind, "")


def overview() -> dict[str, dict]:
    """kind -> what the Background jobs list adds to a pass's last run."""
    #: One look at the runs in flight for all seven kinds, not a snapshot of
    #: every run per kind (L-ui-modernisation-308, /jobs/last-runs 3025 ms).
    live = jobruns.live_kinds()
    return {
        kind: {
            "schedule": schedule(kind), "can_run": True, "stoppable": kind in STOPPABLE,
            "running": running(kind, live),
        }
        for kind in PASS_KINDS
    }


def running(kind: str, live: set[str] | None = None) -> bool:
    if kind == "autonomous":
        from tessellate.ai import autonomous

        return autonomous.is_running()
    with _lock:
        if kind in _running:
            return True
    # A scheduled run the pool never queued (start-up housekeeping) is
    # running too, and Stop on its row has to find it.
    return kind in (jobruns.live_kinds() if live is None else live)


def stop_requested(kind: str) -> bool:
    """For a pass's own loop: has someone pressed Stop?"""
    with _lock:
        return kind in _stop


# -- the runners --------------------------------------------------------------


def _night_shift() -> None:
    from tessellate.api import routes_night
    from tessellate.core import deps

    session = deps.get_db().session()
    try:
        routes_night.run_now(routes_night.RunBody(), session)
    finally:
        session.close()


def run_learned_audit() -> None:
    from tessellate.ai import learned_audit_run

    learned_audit_run.run_job()


def _backup() -> None:
    from tessellate.core import backup, deps, jobruns

    config = deps.get_config()
    keep = int(config.get_preference("backup_retention_count", backup.KEEP_BACKUPS))
    with jobruns.job_run("backup") as run:
        try:
            path = backup.backup_now(
                config.db_path, config.data_dir, keep, run, origin="manual", should_stop=lambda: stop_requested("backup")
            )
        except backup.BackupStopped:
            run.cancel("stopped before the backup was whole; nothing was kept")
            return
        run.result = f"saved {path.name} (Run now)"


def _resurface() -> None:
    from tessellate.ai import resurface
    from tessellate.core import deps, jobruns

    session = deps.get_db().session()
    try:
        with jobruns.job_run("resurface") as run:
            written = resurface.compute_scores(session)
            session.commit()
            if stop_requested("resurface"):
                run.cancel(f"stopped after scoring {written} note{'' if written == 1 else 's'}")
            else:
                run.result = f"scored {written} note{'' if written == 1 else 's'}"
    finally:
        session.close()


def _backfill() -> None:
    from tessellate.ai import embeddings
    from tessellate.core import deps

    embeddings.backfill_missing(deps.get_embeddings(), deps.get_db().session)


#: Housekeeping's two jobs live in `api/app.py` (they read the app's own
#: config and event log), and the app registers them here at import
#: (`register_housekeeping`). A hook rather than an import: this module is
#: reached from the app through `routes_tasks`, and `from tessellate.api import
#: app` here closed the cycle `api.app -> routes_tasks -> core.passes ->
#: api.app` (`tests/test_no_import_cycles.py`). The same shape as
#: `jobstore.set_forget`.
_housekeeping: dict[str, Callable[[], None]] = {}


def register_housekeeping(name: str, work: Callable[[], None]) -> None:
    """Name the work behind a Housekeeping step ("purge-bin", "compact-history")."""
    _housekeeping[name] = work


def _run_housekeeping(name: str) -> None:
    work = _housekeeping.get(name)
    if work is None:
        raise RuntimeError(f"Housekeeping step {name} is not registered: the app has not started.")
    work()


def _purge_bin() -> None:
    _run_housekeeping("purge-bin")


def _compact_history() -> None:
    _run_housekeeping("compact-history")


def clear_dangling_similar(session) -> int:  # noqa: ANN001
    """Clear `filing_similar_id` where the note it names is gone (purged from
    the bin, or lost to a restore). Not a foreign key, so nothing else does
    (ARCHITECTURE.md, L-general-21); the panel already hides a dangling one,
    so this keeps the column honest for exports and the MCP server. Returns
    how many were cleared."""
    from sqlalchemy import select, update

    from tessellate.core.database import Entry

    live = select(Entry.id)
    cleared = session.execute(
        update(Entry)
        .where(Entry.filing_similar_id.is_not(None), Entry.filing_similar_id.not_in(live))
        .values(filing_similar_id=None)
        .execution_options(synchronize_session=False)
    ).rowcount
    session.commit()
    return int(cleared or 0)


def _clear_dangling_similar() -> None:
    from tessellate.core import deps

    session = deps.get_db().session()
    try:
        cleared = clear_dangling_similar(session)
    finally:
        session.close()
    if cleared:
        logger.info("cleared %s near-duplicate marks that named a deleted note", cleared)


def join_contacts_to_notes(stop: Callable[[], bool] = lambda: stop_requested("maintenance")) -> int:
    """Match the people kept by hand to the notes that say their name and are no mention of them yet: the contacts made
    before a contact was matched as it is made, and any a job was stopped for. Nothing new costs no reading, and Stop
    is honoured between chunks. How many mentions it made."""
    from tessellate.entry import name_matching

    return name_matching.match_missed(stop)


def _join_contacts() -> None:
    joined = join_contacts_to_notes()
    if joined:
        logger.info("joined %s notes to the contacts they name", joined)


#: Housekeeping's steps, in order; Stop is honoured between them.
MAINTENANCE_STEPS: tuple[Callable[[], None], ...] = (_purge_bin, _compact_history, _clear_dangling_similar, _join_contacts)


def _maintenance() -> None:
    from tessellate.core import jobruns

    with jobruns.job_run("maintenance") as run:
        done = 0
        names = ("Clear expired notes from the bin", "Tidy the edit history", "Clear near-duplicate marks to deleted notes", "Join contacts to the notes that name them")
        run.plan(list(names[: len(MAINTENANCE_STEPS)]))
        for step in MAINTENANCE_STEPS:
            if stop_requested("maintenance"):
                run.cancel(f"stopped after {done} of {len(MAINTENANCE_STEPS)} steps")
                run.say("Stopped between steps.")
                return
            run.say(f"{names[done]}.")
            step()
            if step is _join_contacts and stop_requested("maintenance"):
                run.cancel(f"stopped after {done} of {len(MAINTENANCE_STEPS)} steps")
                run.say("Stopped part way through the last step; the next run finishes it.")
                return
            done += 1
            run.step(done)
        run.result = "bin cleared of expired notes, edit history tidied, stale near-duplicate marks cleared, contacts joined to their notes"


#: kind -> the function a Run now queues. A dict so a test can stand in.
RUNNERS: dict[str, Callable[[], object]] = {
    "night-shift": _night_shift,
    "learned-audit": run_learned_audit,
    "backup": _backup,
    "resurface": _resurface,
    "embeddings-backfill": _backfill,
    "maintenance": _maintenance,
}


def run_pass(kind: str) -> None:
    """The pool job: the pass, with its running mark around it. Only Run
    now queues it, so its run says the person started it.

    Durable (Brief 9, `jobstore.HANDLERS["pass"]`): a launch after a quit
    mid-pass runs it again, which every runner here tolerates (a backup is
    a fresh copy, the scores and the backfill recompute, housekeeping
    re-checks). A name no longer in `RUNNERS` ends the row with a reason."""
    from tessellate.core import jobruns

    if kind not in RUNNERS:
        raise LookupError(f"No pass named {kind!r} in this version of the app.")
    with _lock:
        _running.add(kind)
    try:
        with jobruns.started_by("you"):
            RUNNERS[kind]()
    finally:
        with _lock:
            _running.discard(kind)
            _stop.discard(kind)


def run_now(kind: str) -> tuple[bool, str]:
    """Start `kind` now. Returns (started, message); never raises."""
    from tessellate.core import deps
    from tessellate.core import jobs as pool

    if kind not in PASS_KINDS:
        return False, "No such pass."
    if kind == "autonomous":
        from tessellate.ai import autonomous

        # The master switch stays the gate (`routes_tasks.trigger_autonomous`
        # says why): Run now never runs a pass someone switched off.
        if not deps.get_config().get_preference("autonomous_tasks_enabled", False):
            return False, "Autonomous background AI is switched off, so it has nothing to run."
        started = autonomous.trigger_now()
        return started, "Started." if started else "It is already running."
    with _lock:
        if kind in _running:
            return False, f"{_label(kind)} is already running."
        _running.add(kind)
        _stop.discard(kind)
    if not pool.enqueue("pass", run_pass, kind, name=_label(kind), dedupe_key=("pass", kind)):
        with _lock:
            _running.discard(kind)
        return False, "Tessellate is shutting down, so nothing was started."
    return True, f"{_label(kind)} started."


def stop(kind: str) -> tuple[bool, str]:
    """Stop `kind` at its next step. Returns (acted, message)."""
    if kind == "autonomous":
        from tessellate.core import jobs as pool

        return pool.cancel_kind("autonomous", "")
    if not running(kind):
        return False, "It had already finished."
    if kind not in STOPPABLE:
        return False, "This pass is one step with nothing to stop between; it finishes in a moment."
    with _lock:
        _stop.add(kind)
    return True, "Stopping at its next step."


def kind_for_label(label: str) -> str:
    """The pass a `/tasks` row names (its name is the pass's label)."""
    return next((kind for kind in PASS_KINDS if _label(kind) == label), "")


def reset_for_tests() -> None:
    with _lock:
        _running.clear()
        _stop.clear()
