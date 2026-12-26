"""Where a snooze or a move lands, from the reminder's own time (L-chat-946)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from tessellate.core import clock
from tessellate.ai import recognise_reminders
from tessellate.core.lazyre import lazy_compile

#: "push the rent reminder back a day", "bring the dentist reminder forward an hour", "make the rent reminder a day later".
_BACK = lazy_compile(
    r"^(?:push|move|shift|put|bring|make|set)\s+(?P<what>\S+(?: \S+)*?\s(?:reminder|task|alarm))\s+"
    r"(?:(?P<way>back|forward)\s+(?:by\s+)?(?P<n>\S+ \w+)|(?:by\s+)?(?P<m>\S+ \w+)\s+(?P<side>later|earlier))$", re.I)


def by_form(text: str) -> tuple[str, int]:
    """(the sentence as "reschedule X by a day", 1 later or -1 earlier). "Push it forward a day" says either way, so it is left as typed."""
    said = " ".join(text.split()).rstrip(" .!")
    found = _BACK.match(said)
    way = ((found["way"] or found["side"]).lower() if found else "")
    if not found or way == "forward" and not said.lower().startswith("bring"):
        return text, 1
    return f"reschedule {found['what']} by {found['n'] or found['m']}", -1 if way in ("forward", "earlier") else 1


def own_wall(item_due: datetime) -> datetime:
    """A stored due time as the person's wall clock says it."""
    from tessellate.core import deps
    from tessellate.core.config import user_now

    own = clock.aware_utc(item_due)
    return own.astimezone(user_now(deps.get_config()).tzinfo).replace(tzinfo=None)


def own_time(item_due: datetime, due: datetime, parsed: dict, now) -> datetime:  # noqa: ANN001
    """The wall time a snooze or move lands on: "by N" adds the length to the
    reminder's own time; a day said with no clock keeps its time of day; a
    clock said with no day keeps its day ("change the rent reminder to 10am"),
    unless that has gone by; anything else is the time read (`due`)."""
    own = own_wall(item_due)
    if parsed.get("by") and now is not None:
        #: To the minute: `now` has its microseconds and `due` may not ("back a day" read 8:59am).
        return own + timedelta(minutes=round((due - now).total_seconds() / 60)) * int(parsed["by"])
    if parsed.get("day_only") and parsed.get("said"):
        return datetime.combine(due.date(), own.time())
    if now is not None and recognise_reminders.clock_only(str(parsed.get("said") or ""), now):
        kept = datetime.combine(own.date(), due.time()) + timedelta(days=due.time() == datetime.min.time())
        return kept if kept > now else due
    return due
