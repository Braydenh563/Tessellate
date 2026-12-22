"""The numbers kept in this notebook: `kept_numbers` over its visible notes, less the ones the person put away.

Every surface reads through `series`: Ask and Chat, the Numbers you keep sheet, a note's Connections and the day digest.
Private, deleted, draft and board notes never reach the reader (`repo/visible_notes.with_figures`).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from tessellate.ai import kept_numbers, kept_numbers_ask
from tessellate.ai.kept_numbers import Series
from tessellate.core import deps
from tessellate.core.config import on_users_clock
from tessellate.core.database import Entry, writes
from tessellate.repo import visible_notes

#: The keys of the series put away ("Not this number"), a plain preference: it goes with a backup and holds no value.
HIDDEN_KEY = "kept_numbers_hidden"
HIDDEN_MOST = 200
#: The newest notes holding a figure that are read; past this the notebook's oldest readings wait.
NOTE_LIMIT = 6_000

#: So many notes with a figure are read while a page waits, about 0.4 ms each.
AT_HAND = 400

_KEPT: dict = {}


def everything(session: Session) -> list[Series]:
    """Every series, the ones put away too. Read again only when a note changed, or the space or its locks did."""
    info, settings = session.info, deps.get_config()

    def here(at: datetime) -> datetime:
        """The stored instant on the person's own clock: a run at 23:30 is that day's, not the next."""
        return on_users_clock(settings, at.replace(tzinfo=timezone.utc)).replace(tzinfo=None)

    key = (str(session.get_bind().url), info.get("workspace_id"), tuple(sorted(info.get("sealed_workspaces") or ())), writes(Entry), str(settings.get_preference("timezone", "") or ""))
    if _KEPT.get("key") != key:
        rows = visible_notes.with_figures(session, limit=NOTE_LIMIT)
        _KEPT.update(key=key, series=kept_numbers.read([{"id": r.id, "content": r.content, "created_at": here(r.created_at)} for r in rows]))
    return _KEPT["series"]


def hidden() -> list[str]:
    kept = deps.get_config().get_preference(HIDDEN_KEY, [])
    return [str(k) for k in kept] if isinstance(kept, list) else []


def put_away(key: str, away: bool) -> None:
    keys = [k for k in hidden() if k != key]
    deps.get_config().set_preference(HIDDEN_KEY, [*keys, key][-HIDDEN_MOST:] if away else keys)


def series(session: Session) -> list[Series]:
    """The numbers kept, the one written most first."""
    away = set(hidden())
    return [s for s in everything(session) if s.key not in away]


def one(session: Session, key: str) -> Series | None:
    return next((s for s in everything(session) if s.key == key), None)


def in_note(session: Session, note_id: int) -> list[dict]:
    """The kept numbers a note holds a reading of, for its Connections."""
    out = []
    for kept in series(session):
        said = [kept.shown(r) for r in kept.readings if r.note_id == note_id]
        if said:
            out.append({"key": kept.key, "label": kept.label, "said": ", ".join(said), "count": len(kept.readings)})
    return out


def records(session: Session, today: date) -> list[dict]:
    """The numbers whose latest reading, today's or yesterday's, went past every one before it."""
    out = []
    for kept in series(session):
        latest = kept.readings[-1]
        if latest.at.date() < today - timedelta(days=1) or not (word := kept_numbers.record(kept)):
            continue
        out.append({"key": kept.key, "label": kept.label, "word": word, "said": kept.shown(latest), "count": len(kept.readings),
                    "today": latest.at.date() == today})
    return out


def at_hand(session: Session) -> bool:
    """Whether a page can read the numbers as it draws: read once since the app started (`warm_reads`), or few enough
    notes to read now. A large notebook's first reading takes seconds, and the dashboard waits for nothing."""
    return bool(_KEPT) or len(visible_notes.with_figures(session, limit=AT_HAND + 1)) <= AT_HAND


def brief(kept: Series, today: date) -> dict:
    latest = kept.readings[-1]
    return {"key": kept.key, "label": kept.label, "count": len(kept.readings), "said": kept.shown(latest),
            "day": latest.at.date().isoformat(), "summary": kept_numbers_ask.summary(kept, today, link=False)}


def whole(kept: Series, today: date) -> dict:
    """One number with everything its sheet shows."""
    return {**brief(kept, today), "hidden": kept.key in hidden(), "chart": kept_numbers_ask.chart(kept),
            "text": kept_numbers.as_list(kept, today), "example": kept.shown(kept.readings[-1]),
            "readings": [{"note_id": r.note_id, "day": r.at.date().isoformat(), "said": kept.shown(r), "words": r.words} for r in reversed(kept.readings)]}
