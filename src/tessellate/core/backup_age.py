"""How old a backup is, on a computer whose clock may have been wrong (L-general-3307).

A backup's name carries its moment and the newest name is the newest backup:
the list, the prune and the folder a second copy goes to all sort by it. After
a clock that ran ahead was put right, a new backup's name sorted before the
wrong ones, so the prune deleted the file it had just made, and nothing was due
until the wrong date came round. Two rules answer it: a name is never earlier
than the newest one there (`next_stamp`), and a file dated in the future says
nothing about when it was made, so it counts as old (`age_hours`).
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tessellate.core import clock

_STAMP = "%Y%m%d-%H%M%S"

#: Two clocks a few minutes apart (a shared folder, a time server's nudge) are not a wrong clock.
AHEAD_HOURS = 0.25


def next_stamp(newest: str) -> str:
    """The stamp for a backup made now: this moment, or a second after `newest`
    (the newest name's own stamp, empty with none) when that is not earlier."""
    now = clock.utc().strftime(_STAMP)
    if not newest or newest <= now:
        return now
    try:
        return (datetime.strptime(newest, _STAMP) + timedelta(seconds=1)).strftime(_STAMP)
    except (ValueError, OverflowError):
        return now


def age_hours(path: Path) -> float:
    """Hours since the file was written; endless when it is dated in the future."""
    age = (clock.utc() - datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)).total_seconds() / 3600
    return math.inf if age < -AHEAD_HOURS else max(0.0, age)
