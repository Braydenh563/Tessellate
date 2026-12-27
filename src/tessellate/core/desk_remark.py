"""The one line a day the desk companion says about the notebook (L-chat-1382).

The words are the in-app companion's (`remarks_warm.found_for`, the composer's, no model), picked here because the page is
hidden whenever the desk figure shows. A desktop is in view of others, so a remark is dropped when anything it names is a
private, binned or missing note (the reminder's own note too), and nothing but the day it was said is kept."""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any, Callable

from tessellate.core.database import Entry, Reminder, Space

logger = logging.getLogger(__name__)

#: Seconds after the figure shows before it speaks, and between later looks (the day may change while it is up).
SETTLE, AGAIN = 20.0, 1200.0
#: The day the desktop last said its line (ISO date).
SAID_PREF = "desktop_companion_remark_day"


#: The remarks are the dashboard's to build: `api/remarks_warm` registers its own here at import, so `core` imports
#: nothing from `api` (as `reminder_notifier.register_notebook_open`). Nobody registered, nothing is said.
_hooks: dict[str, Callable] = {}


def register_remarks(found_for: Callable) -> None:
    """`found_for(session, now)`: the best remarks for now, as the dashboard shows them."""
    _hooks["remarks"] = found_for


def _remarks(session: Any, now: datetime) -> list[dict]:
    found_for = _hooks.get("remarks")
    return found_for(session, now) if found_for else []


def _open(session: Any, entry_id: Any) -> bool:
    entry = session.get(Entry, entry_id)
    if entry is None or entry.is_private or entry.is_deleted:
        return False
    space = session.get(Space, entry.workspace_id) if entry.workspace_id else None
    return space is None or not space.is_private


def _sayable(session: Any, remark: dict) -> bool:
    from tessellate.ai.reminder_private import spoken

    ids = [*(remark.get("sources") or []), remark.get("note_id")]
    if remark.get("reminder_id") is not None:
        reminder = session.get(Reminder, remark["reminder_id"])
        if reminder is None or not spoken(session, [reminder]):
            return False
        ids.append(reminder.entry_id)
    return all(_open(session, i) for i in ids if isinstance(i, int))


def pick(session: Any, config: Any, now: datetime) -> str | None:
    """Today's line, or None: already said today, the "Lines written from your notes" switch off, or nothing sayable.
    In a quiet hour only a reminder due is said, as in the app."""
    from tessellate.ai import adapt_feeds
    from tessellate.ai.reminder_private import spoken

    if config.get_preference("personal_wording", True) is False or config.get_preference(SAID_PREF, "") == now.date().isoformat():
        return None
    quiet = adapt_feeds.quiet()
    #: An "overdue" line quotes several reminders and names only the first, so the words are checked too.
    hidden = [r.text.strip() for r in session.query(Reminder).filter(Reminder.done.is_(False), Reminder.entry_id.is_not(None)) if not _open(session, r.entry_id)]
    open_ones = session.query(Reminder).filter(Reminder.done.is_(False)).all()
    said = {r.id for r in spoken(session, open_ones)}  # the chat's one rule: nothing private is said aloud
    hidden += [r.text.strip() for r in open_ones if r.id not in said]
    for remark in _remarks(session, now):
        if (not quiet or remark["kind"] == "due") and _sayable(session, remark) and not any(t and t in remark["text"] for t in hidden):
            return remark["text"].replace("**", "")
    return None


def said(config: Any, now: datetime) -> None:
    config.set_preference(SAID_PREF, now.date().isoformat())


def offer(stop: threading.Event, say: Callable[[str], None]) -> None:
    """While the figure is up (its own thread, ended by `stop`): after `SETTLE`, and every `AGAIN`, say today's line if
    it has not been said."""
    from tessellate.core import deps
    from tessellate.core.config import user_now

    wait = SETTLE
    while not stop.wait(wait):
        wait = AGAIN
        try:
            config, now = deps.get_config(), user_now(deps.get_config())
            with deps.get_db().session() as session:
                line = pick(session, config, now)
            if line and not stop.is_set():
                say(line)
                said(config, now)
        except Exception:  # noqa: BLE001 - a line that cannot be read is not said
            logger.warning("desk companion: today's line could not be read", exc_info=True)
