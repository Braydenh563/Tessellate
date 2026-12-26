"""The daily backup, at the start and while the app stays open (L-general-3307).

It used to run at the start alone, so an app left open for a week (a desktop
window, a small server) took one backup in that week and said "once a day".
The check now runs every ten minutes as well, and `stale` tells the page when
the last good backup is old because the daily one keeps failing: a failure was
only ever a line in the log and in Settings.
"""

from __future__ import annotations

import logging
import math
import threading

from tessellate.core import backup, backup_age, backup_records, deps, jobruns

logger = logging.getLogger("tessellate.startup")

TICK_SECONDS = 600
#: A failed one is tried again after an hour, not every tick: a full disk stays
#: full for a while, and each try writes most of a copy first.
RETRY_TICKS = 6
#: One missed day is a computer that was off. Three with a failure is a safety net that is gone.
STALE_DAYS = 3

_lock = threading.Lock()
_stop: threading.Event | None = None


def run_if_due(why: str, when: str) -> bool:
    """Take today's backup when it is due. False when it was tried and failed: never an exception."""
    try:
        config = deps.get_config()
        keep = int(config.get_preference("backup_retention_count", backup.KEEP_BACKUPS))
        if backup.backup_is_due(config.db_path, config.data_dir):
            with jobruns.job_run("backup", origin="schedule", why=why) as run:
                path = backup.backup_now(config.db_path, config.data_dir, keep, run, origin="daily")
                run.result = f"saved {path.name} (the daily backup {when})"
        #: Every look holds the folder to the retention number, not only a
        #: day with a backup due: the safety copy before a migration
        #: (`database.py`) is taken with no notebook preference to read, and
        #: it left four backups under a limit of three (the owner, 2026-10-11).
        backup.prune(config.data_dir, keep)
        return True
    except Exception:  # noqa: BLE001  # a failed backup must never block the start or end the loop
        # Without this line and `stale`, a backup that has been failing for
        # months looks exactly like one that has been working.
        logger.warning("today's local backup didn't run: check Settings, Logs", exc_info=True)
        return False


def _loop(stop: threading.Event) -> None:
    skip = 0
    while not stop.wait(TICK_SECONDS):
        if skip:
            skip -= 1
        elif not run_if_due("Today's backup came due while the app was open.", "while the app was open"):
            skip = RETRY_TICKS - 1


def _running() -> bool:
    return _stop is not None and not _stop.is_set()


def start() -> None:
    """Start the ten-minute check. Idempotent; the start's housekeeping takes the first look itself."""
    global _stop
    from tessellate.core import jobs

    with _lock:
        if _running():
            return
        stop = _stop = threading.Event()
        jobs.thread("daily-backup", lambda: _loop(stop), stop=stop.set)


def stale() -> str:
    """One sentence for the notice when the last good backup is old and the last
    try did not work: what happened, what is safe, what to press. Empty otherwise."""
    config = deps.get_config()
    last = next((row for row in jobruns.last_runs() if row["kind"] == "backup"), None)
    if not last or last["status"] in ("never", "ok", "running"):
        return ""
    newest = next(iter(backup_records.own(backup.backup_files(config.data_dir))), None)  # a phone's is no daily one
    hours = backup_age.age_hours(newest) if newest else math.inf
    if hours < STALE_DAYS * 24:
        return ""
    why = f" ({last['error'].rstrip('.')})" if last["error"] else ""
    old = f"the last good one is {int(hours // 24)} days old" if math.isfinite(hours) else "there is no good one from this week"
    return f"The daily backup did not work{why}, and {old}. Your notes are safe where they are. Open backups, then press Back up now."
