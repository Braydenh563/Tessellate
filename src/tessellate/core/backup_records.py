"""What made each backup (a small file beside it), and which backups a prune may delete.

Beside `core/backup.py`, which writes the backups and is at the size bar.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
from pathlib import Path

from tessellate.core.backup_age import age_hours

#: What made a backup, in the words its row shows (INBOX 805, the owner:
#: "the backups need more file info and details"). Kept in a small record
#: beside the file (`<name>.json`), not in the name, so every backup taken
#: before this stays readable and restorable: it just says nothing about
#: where it came from.
ORIGINS: dict[str, str] = {
    "daily": "Automatic daily backup",
    "manual": "Made by you",
    "device": "Made from another device",
    "update": "Before an update",
    "restore": "Before a restore",
    "erase": "Before deleting everything",
    "skill": "Before a skill run",
    "older": "Written in an older version",
}

#: Backups the person at the computer did not ask for, and how many of each are kept. They are outside the
#: number of backups to keep: a phone that made four, or a morning of skill runs, deleted every backup the
#: owner had (audit w-security-1222). The copy taken before everything was deleted is one too: a week of daily
#: backups of the empty notebook pushed it out, and with it all there was (L-general-4646). So is what an older version wrote (`older_notebook`).
APART = {"device": 3, "skill": 3, "erase": 3, "older": 3}
#: A device's oldest backup gives up its place after this long, never sooner.
DEVICE_HOURS = 24


def record_path(path: Path) -> Path:
    return path.with_name(f"{path.name}.json")


def write_record(path: Path, origin: str, checked: bool, **more: str) -> None:
    """Best-effort: a backup without its record is still a backup. `more` is
    where a second copy went (`copied_to`) or why it did not (`copy_error`)."""
    try:
        record_path(path).write_text(json.dumps({"origin": origin, "checked": checked, **more}), encoding="utf-8")
    except OSError:
        logging.getLogger(__name__).debug("could not write the record beside %s", path.name, exc_info=True)


def private_copy(source: Path, destination: Path) -> None:
    """Copy a file so that only this account can read it, from its first byte: a folder the person
    chose is not closed to other accounts as the app's own is (L-general-3828). On Windows the
    folder's own permissions decide, as they do for every file there."""
    destination.unlink(missing_ok=True)  # a left-over one would keep its own mode, or be a link elsewhere
    handle = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(handle, "wb") as out, open(source, "rb") as whole:
        shutil.copyfileobj(whole, out, 1 << 20)


def make_private(path: Path) -> None:
    """Close a copy made before copies were private. Best effort: a drive without Unix modes keeps its own rules."""
    try:
        if os.name == "posix" and path.exists() and path.stat().st_mode & 0o077:
            path.chmod(0o600)
    except OSError:
        logging.getLogger(__name__).debug("could not close %s to other accounts", path.name, exc_info=True)


def read_record(path: Path) -> dict:
    try:
        data = json.loads(record_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def forget_record(path: Path) -> None:
    """Remove a backup's record with it (a delete, a prune)."""
    record_path(path).unlink(missing_ok=True)


def _lane(path: Path) -> str:
    """Which count a backup belongs to: one of `APART`, or "" for the person's own."""
    origin = str(read_record(path).get("origin") or "")
    return origin if origin in APART else ""


def own(files: list[Path]) -> list[Path]:
    """The backups that count as the person's: a phone's or a skill run's is no daily backup."""
    return [path for path in files if not _lane(path)]


def past_keep(files: list[Path], keep: int) -> list[Path]:
    """The ones of `files` (newest first) a prune deletes: past `keep`, or past its own count for each of `APART`."""
    left = {"": max(0, keep), **APART}
    stale = []
    for path in files:
        lane = _lane(path)
        left[lane] -= 1
        if left[lane] < 0:
            stale.append(path)
    return stale


def keep_when_making(origin: str, keep: int) -> int:
    """How many of the person's own backups stay when one of this origin is made: all of them for `APART`."""
    return sys.maxsize if origin in APART else keep


def device_may_make_one(files: list[Path]) -> bool:
    """Whether another device may make a backup now: it has a place free, or its oldest is a day old."""
    made = [path for path in files if _lane(path) == "device"]
    return len(made) < APART["device"] or age_hours(made[APART["device"] - 1]) >= DEVICE_HOURS
