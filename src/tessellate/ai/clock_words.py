"""How an answer says a clock time, following Settings' `time_format` (L-chat-335)."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import recognise

#: The clock the person chose: "12", "24" or "auto" (follows the date order's locale).
_TIME_FORMAT = {"setting": "auto"}


def configure_time_format(setting: str | None) -> None:
    _TIME_FORMAT["setting"] = setting if setting in ("12", "24") else "auto"


def clock_time(at: datetime) -> str:
    """The one way an answer says a time: "7pm" or "7:30pm" on a 12 hour clock, "19:00" on a 24 hour one."""
    twelve = _TIME_FORMAT["setting"] == "12" or (_TIME_FORMAT["setting"] == "auto" and recognise._reads_month_first(None))
    if not twelve:
        return f"{at:%H:%M}"
    mark = "pm" if at.hour >= 12 else "am"
    return f"{at.hour % 12 or 12}{f':{at.minute:02d}' if at.minute else ''}{mark}"
