"""`adapt_answers` in use (L-chat-2238): what chat and reminders teach it, what reads it, and its Adapt to me source.

The store stays plain (a data dir and a clock); this is where the app's clock, data dir and switch come in.
A style is learned from what the person asks for ("shorter answers", "more detail", "plain words"), and is read by
`chat_directives` as the lowest layer under the saved preferences and the chat's own, so anything said wins over it.
"""

from __future__ import annotations

import logging
from datetime import timedelta, timezone

from sqlalchemy.orm import Session

from tessellate.ai import adapt, adapt_answers, adapt_store, learning
from tessellate.core import deps

log = logging.getLogger("tessellate.adapt")

#: The learned style as the held directive it applies, and as the page words it.
KEYS = {"shorter": "brief", "longer": "detailed", "plainer": "plain"}
STYLE_OF = {key: style for style, key in KEYS.items()}
#: The one-tap way back offered with the once-only line.
UNDO_ASK = "Undo that default"


def _dir():  # noqa: ANN202
    try:
        return deps.get_config().data_dir
    except Exception:  # noqa: BLE001  # no app state: nothing to read or write
        log.debug("adapt answers: no app state", exc_info=True)
        return None


def _data_dir():  # noqa: ANN202
    """The data dir, or None while Adapt to me is off."""
    return None if adapt.ignoring() else _dir()


def _now(tz_offset_minutes: int = 0):  # noqa: ANN202
    from tessellate.core.database import utcnow

    return utcnow().replace(tzinfo=timezone.utc).astimezone(timezone(timedelta(minutes=tz_offset_minutes)))


def learned_keys() -> list[str]:
    """The directive keys the learned default puts in force."""
    data_dir = _data_dir()
    style = adapt.quiet(adapt_answers.default_style, data_dir) if data_dir else None
    return [KEYS[style]] if style in KEYS else []


def asked(key: str) -> str | None:
    """Count one request for the style of `key` ("normal" clears the default). The line to say, once, or None."""
    data_dir = _data_dir()
    if data_dir is None:
        return None
    if key == "normal":
        adapt.quiet(adapt_answers.remove, data_dir, "style")
        return None
    counted = adapt.quiet(adapt_answers.record_ask, data_dir, STYLE_OF[key], _now())
    return counted["say"] if counted else None


def undo_default() -> None:
    data_dir = _data_dir()
    if data_dir:
        adapt.quiet(adapt_answers.undo, data_dir)


def acted(session: Session, entry_id: int | None, action: str, tz_offset_minutes: int = 0) -> None:
    """A reminder done or snoozed, at the person's own hour. `entry_id` is its note: a private one teaches nothing."""
    data_dir = _data_dir()
    if data_dir and not adapt.quiet(learning.about_private, session, [entry_id], otherwise=True):
        adapt.quiet(adapt_answers.record_reminder, data_dir, action, _now(tz_offset_minutes))


def suggested_hours() -> list[int]:
    data_dir = _data_dir()
    return adapt.quiet(adapt_answers.suggest_hours, data_dir, _now(), otherwise=[]) if data_dir else []


# --- Settings, What it learned from you -----------------------------------------------------------


def _keeping(data_dir, change) -> object:  # noqa: ANN001
    """Run `change`, return the undo of it."""
    return adapt_store.undoable_file(data_dir, adapt_answers.NAME, adapt_answers.EMPTY, change)


def _list(_session) -> list[dict]:  # noqa: ANN001
    data_dir = _dir()
    if data_dir is None:
        return []
    # Listed with learning off too, so what was learned can still be seen and removed.
    return [{"id": r["id"], "text": f"{r['label']}: {r['value']}", "why": r["why"]} for r in adapt_answers.list_items(data_dir, _now())]


def _edit(_session, item_id: str, text: str):  # noqa: ANN001, ANN202
    style = text.rsplit(":", 1)[-1].strip().lower()
    if item_id != "style" or style not in adapt_answers.STYLES:
        raise adapt.Unsupported("Use shorter, longer or plainer.")
    return _keeping(_dir(), lambda: adapt_answers.edit(_dir(), item_id, style))


def _remove(_session, item_id: str):  # noqa: ANN001, ANN202
    if item_id not in {r["id"] for r in _list(_session)}:
        raise adapt.Unknown("That isn't something it learned.")
    return _keeping(_dir(), lambda: adapt_answers.remove(_dir(), item_id))


def _reset(_session):  # noqa: ANN001, ANN202
    count = len(_list(_session))
    return count, _keeping(_dir(), lambda: adapt_answers.reset(_dir()))


adapt.register("answers", "Answer defaults and reminder times", why="What you keep asking for.", list=_list, edit=_edit,
               remove=_remove, reset=_reset, order=55)
