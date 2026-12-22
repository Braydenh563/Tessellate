"""Answer defaults and reminder times (L-chat-2238).

Answer style: when the person asks for shorter, longer or plainer answers
three times alike in a row, the default moves and the person is told once,
with Undo. Reminder times: suggested from the hours the person acts on or
snoozes reminders. Both are counts over a clock reading and a word, never
note text.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt_store as store

NAME = "answers"
STYLES = ("shorter", "longer", "plainer")
AFTER = 3
#: Three recent acts at one hour, with room for the days they are spread over (two never reach it).
NEEDED = 2.5
#: `chosen` is the style the person typed on the Adapt page: its reason is that, not the three asks.
EMPTY = {"asks": [], "default": None, "told": False, "previous": None, "times": [], "chosen": None}


def _data(data_dir: Path) -> dict:
    return {**EMPTY, **store.read(data_dir, NAME, {})}


def record_ask(data_dir: Path, style: str, now: datetime) -> dict:
    """Count one request. Returns `{"moved": style | None, "say": str | None}`: `say` once only."""
    out = {"moved": None, "say": None}
    if style not in STYLES or not store.is_on(data_dir):
        return out
    data = _data(data_dir)
    data["asks"] = (data["asks"] + [style])[-AFTER:]
    if data["asks"] == [style] * AFTER and data["default"] != style:
        data["previous"] = data["default"]
        data["default"] = style
        out["moved"] = style
        if not data["told"]:
            data["told"] = True
            out["say"] = f"I'll make answers {style} from now on."
    store.write(data_dir, NAME, data)
    return out


def default_style(data_dir: Path) -> str | None:
    return _data(data_dir)["default"] if store.is_on(data_dir) else None


def undo(data_dir: Path) -> str | None:
    """Put the default back where it was; the next three-in-a-row may move it again."""
    data = _data(data_dir)
    data["default"], data["previous"], data["asks"] = data["previous"], None, []
    store.write(data_dir, NAME, data)
    return data["default"]


def record_reminder(data_dir: Path, action: str, now: datetime) -> bool:
    """`action` is "done" or "snooze" at the clock hour it happened."""
    if action not in ("done", "snooze") or not store.is_on(data_dir):
        return False
    data = _data(data_dir)
    data["times"] = (data["times"] + [{"action": action, "at": now.isoformat(), "hour": now.hour}])[
        -300:
    ]
    store.write(data_dir, NAME, data)
    return True


def suggest_hours(data_dir: Path, now: datetime, limit: int = 2) -> list[int]:
    """Hours reminders were acted on, best first; a snooze counts against its hour. Needs three recent acts."""
    score: dict[int, float] = {}
    if not store.is_on(data_dir):
        return []
    for t in _data(data_dir)["times"]:
        w = store.decay(1.0, t["at"], now) * (1.0 if t["action"] == "done" else -0.5)
        score[t["hour"]] = score.get(t["hour"], 0.0) + w
    return [h for h, s in sorted(score.items(), key=lambda p: (-p[1], p[0])) if s >= NEEDED][:limit]


def list_items(data_dir: Path, now: datetime) -> list[dict]:
    rows = []
    data = _data(data_dir)
    d = data["default"]
    if d:
        rows.append(
            {
                "id": "style",
                "label": "Answer length",
                "value": d,
                "why": "You chose this." if data["chosen"] == d else "You asked for answers this way three times.",
            }
        )
    rows.extend(
        {
            "id": f"hour:{h}",
            "label": "Reminder time",
            "value": f"{h:02d}:00",
            "why": "You usually act on reminders then.",
        }
        for h in suggest_hours(data_dir, now)
    )
    return rows


def edit(data_dir: Path, item_id: str, value: str) -> None:
    if item_id == "style" and value in STYLES:
        data = _data(data_dir)
        data["previous"], data["default"], data["chosen"] = data["default"], value, value
        store.write(data_dir, NAME, data)


def remove(data_dir: Path, item_id: str) -> None:
    data = _data(data_dir)
    if item_id == "style":
        data["default"], data["previous"], data["asks"], data["chosen"] = None, None, [], None
    else:
        data["times"] = [t for t in data["times"] if f"hour:{t['hour']}" != item_id]
    store.write(data_dir, NAME, data)


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)
