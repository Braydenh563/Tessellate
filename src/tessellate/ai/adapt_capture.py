"""Capture defaults: a guess at a new note's category, and tags to offer it (L-general-2322).

Counts which category and tags the person's notes got, by time-of-day part,
and which chips they removed. Only categories and tags are stored, never
note text, and a private note is never recorded. The caller passes the
current corrections' `excluded_categories` (ai.learning) so a category the
person keeps moving notes out of is not guessed.
"""

from __future__ import annotations

import importlib
import logging
from collections import Counter
from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt_store as store

log = logging.getLogger("tessellate.adapt")
NAME = "capture"
MIN_SCORE = 1.5  # about two recent notes before a chip appears
MAX_TAGS = 3
#: Rows kept, one per name a note got: about the last 300 notes.
KEEP = 1200
#: `named` holds the tags the person typed in Adapt to me: offered before any note has them. `renamed` holds the
#: rows (`category:Work`) they gave a new name there, so the reason does not say the notes were filed under it.
EMPTY: dict = {"filed": [], "removed": [], "named": [], "renamed": []}


def part(hour: int) -> str:
    return (
        "night" if hour < 6 else "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    )


def _atoms(filed: list[dict]) -> list[dict]:
    """One row per category and per tag. A note's names were one row (an older file still has them so), and
    taking one tag off rewrote the row, so its undo could not tell its own change from the next one's.
    A row with neither is a note saved (`_habits` counts them); it stays as it is."""
    out = []
    for f in filed:
        if not (f["category"] or f["tags"]):
            out.append(f)
        if f["category"]:
            out.append({**f, "tags": []})
        out.extend({**f, "category": "", "tags": [tag]} for tag in f["tags"])
    return out


def _data(data_dir: Path) -> dict:
    data = {**EMPTY, **store.read(data_dir, NAME, {})}
    return {**data, "filed": _atoms(data["filed"]), "removed": list(data["removed"])}


def named(data_dir: Path) -> list[str]:
    return _data(data_dir)["named"]


def stored_tags(data_dir: Path) -> list[str]:
    return [tag for f in _data(data_dir)["filed"] for tag in f["tags"]]


def forget_tags(data_dir: Path, tags: set[str]) -> None:
    """Tags now only private notes carry (lower case): their rows and removals leave the file."""
    data = _data(data_dir)
    filed = [f for f in data["filed"] if not any(t.lower() in tags for t in f["tags"])]
    removed = [r for r in data["removed"] if r["kind"] != "tag" or r["value"].lower() not in tags]
    if (len(filed), len(removed)) != (len(data["filed"]), len(data["removed"])):
        store.write(data_dir, NAME, {**data, "filed": filed, "removed": removed})


def undoable(data_dir: Path, change) -> object:  # noqa: ANN001
    """Run `change` and hand back the undo of it alone."""

    def put(value: dict) -> None:
        if value == EMPTY:
            store.wipe(data_dir, NAME)
        else:
            store.write(data_dir, NAME, value)

    return store.undoable(f"{store.folder(data_dir)}/{NAME}", lambda: _data(data_dir), put, change)


def record_filed(
    data_dir: Path, category: str | None, tags: list[str], now: datetime, private: bool = False, note: bool = False
) -> bool:
    """`note` says a new note was saved, whatever it was given; a move only files one."""
    if not store.allow(data_dir, private) or not (note or category or tags):
        return False
    data = _data(data_dir)
    filed = {"category": category or "", "tags": sorted(set(tags)), "at": now.isoformat(), "part": part(now.hour)}
    saved = [{**filed, "category": "", "tags": []}] if note and (category or tags) else []
    data["filed"] = [*data["filed"], *_atoms([filed]), *saved][-KEEP:]
    store.write(data_dir, NAME, data)
    return True


def record_removed(data_dir: Path, kind: str, value: str, now: datetime) -> bool:
    """The person took a guessed chip off (`kind` is category or tag): it is guessed less."""
    if not store.is_on(data_dir):
        return False
    data = _data(data_dir)
    data["removed"].append({"kind": kind, "value": value, "at": now.isoformat()})
    store.write(data_dir, NAME, data)
    return True


def _weight(row: dict, now: datetime) -> float:
    """Decayed; this time of day counts half again."""
    return store.decay(1.0, row["at"], now) * (1.5 if row["part"] == part(now.hour) else 1.0)


def _scores(data: dict, now: datetime) -> tuple[dict[str, float], dict[str, float]]:
    """Decayed (category, tag) scores (`_weight`); a removal counts against."""
    cats: dict[str, float] = {}
    tags: dict[str, float] = {}
    for f in data["filed"]:
        w = _weight(f, now)
        if f["category"]:
            cats[f["category"]] = cats.get(f["category"], 0.0) + w
        for t in f["tags"]:
            tags[t] = tags.get(t, 0.0) + w
    for r in data["removed"]:
        pool = cats if r["kind"] == "category" else tags
        if r["value"] in pool:
            pool[r["value"]] -= 4.0 * store.decay(1.0, r["at"], now)
    return cats, tags


def _habits(data: dict, tags: dict[str, float], now: datetime) -> list[str]:
    """The tags on most recent notes, strongest first. Measured against the notes saved (one `at` each; a row with a
    category alone is a move, or counted by its note's own row), not the tags' total: a note may carry several."""
    saved = (f for f in data["filed"] if f["tags"] or not f["category"])
    notes = sum({f["at"]: _weight(f, now) for f in saved}.values())
    habits = ((s, t) for t, s in tags.items() if s >= MIN_SCORE and s > notes * 0.6)
    return [t for _s, t in sorted(habits, reverse=True)[:MAX_TAGS]]


def guess(data_dir: Path, now: datetime, excluded: set[str] = frozenset()) -> dict:
    """`{"category": {value, why} | None, "tags": [{value, why}]}`; empty while the switch is off.

    The category is a default that Save takes; a tag is only an offer, added when pressed."""
    if not store.is_on(data_dir):
        return {"category": None, "tags": []}
    data = _data(data_dir)
    cats, tags = _scores(data, now)
    hit = [(s, c) for c, s in cats.items() if s >= MIN_SCORE and c not in excluded]
    #: Only a clear habit: the winner holds most (over 60%) of the recent weight.
    total = sum(s for s in cats.values() if s > 0)
    best = max(hit) if hit else None
    top = best[1] if best and best[0] > total * 0.6 else None
    return {
        "category": {"value": top, "why": f"Your recent notes this {part(now.hour)} went here."}
        if top
        else None,
        "tags": [{"value": t, "why": "You tagged recent notes like this."} for t in _habits(data, tags, now)],
    }


def list_items(data_dir: Path, now: datetime) -> list[dict]:
    g = guess(data_dir, now)
    rows = []
    if g["category"]:
        rows.append(
            {
                "id": "category:" + g["category"]["value"],
                "label": "Default category",
                "value": g["category"]["value"],
                "why": g["category"]["why"],
            }
        )
    rows += [
        {"id": "tag:" + t["value"], "label": "Offered tag", "value": t["value"], "why": t["why"]}
        for t in g["tags"]
    ]
    for row in rows:
        if row["id"] in _data(data_dir)["renamed"]:
            row["why"] = "From your recent notes, under the name you gave it."
    return rows


def _is(row: dict, kind: str, value: str) -> bool:
    return row["category"] == value if kind == "category" else value in row["tags"]


def remove(data_dir: Path, item_id: str, now: datetime) -> None:
    """Remove one learned default: forget its history and stop guessing it."""
    kind, _, value = item_id.partition(":")
    data = _data(data_dir)
    data["filed"] = [f for f in data["filed"] if not _is(f, kind, value)]
    data["removed"] = [r for r in data["removed"] if r["value"] != value]
    data["named"] = [name for name in data["named"] if kind != "tag" or name != value]
    data["renamed"] = [row for row in data["renamed"] if row != item_id]
    store.write(data_dir, NAME, data)


def edit(data_dir: Path, item_id: str, new_value: str, now: datetime) -> None:
    """Rename a learned default (a category or tag the person calls something else)."""
    kind, _, value = item_id.partition(":")
    if new_value == value:
        return
    data = _data(data_dir)
    #: A note that already had the new name goes on counting it once.
    has = Counter(f["at"] for f in data["filed"] if _is(f, kind, new_value))
    filed: list[dict] = []
    for f in data["filed"]:
        if _is(f, kind, value):
            if has[f["at"]]:
                has[f["at"]] -= 1
                continue
            f = {**f, "category": new_value} if kind == "category" else {**f, "tags": [new_value]}
        filed.append(f)
    data["filed"] = filed
    new_id = f"{kind}:{new_value}"
    data["renamed"] = [*(row for row in data["renamed"] if row not in (item_id, new_id)), new_id]
    if kind == "tag" and new_value not in data["named"]:
        data["named"] = [*data["named"], new_value]
    store.write(data_dir, NAME, data)


def learn(data_dir: Path, category: str | None, tags: list[str], guessed: list[str], now: datetime, private: bool) -> bool:
    """A new note the person saved. `guessed` ("category:X") is what they only kept, so not counted again;
    a tag is always theirs, typed or pressed."""
    kept = category if f"category:{category}" not in guessed else None
    return record_filed(data_dir, kept, tags, now, private=private, note=True)


def forget_tags(gone: set[str]) -> None:
    """These tags left the notebook with their last note: their rows go. A name typed in Adapt to me stays."""
    try:
        data_dir = importlib.import_module("tessellate.core.deps").get_config().data_dir
        data = _data(data_dir)
        filed = [f for f in data["filed"] if not gone.intersection(f["tags"])]
        removed = [r for r in data["removed"] if r["kind"] != "tag" or r["value"] not in gone]
        if (len(filed), len(removed)) != (len(data["filed"]), len(data["removed"])):
            store.write(data_dir, NAME, {**data, "filed": filed, "removed": removed})
    except Exception:  # noqa: BLE001  # forgetting never stops a delete
        log.warning("couldn't forget the tags of a deleted note", exc_info=True)


def learn_move(category: str) -> None:
    """A note moved by hand teaches the defaults where notes like it go."""
    if category == "Uncategorised":
        return
    try:
        #: Asked for by name: the entry layer calls this and `core.deps` imports back to it (cycle lint).
        deps = importlib.import_module("tessellate.core.deps")
        if importlib.import_module("tessellate.ai.adapt").on():
            config = deps.get_config()
            now = importlib.import_module("tessellate.core.config").user_now(config)
            record_filed(config.data_dir, category, [], now)
    except Exception:  # noqa: BLE001  # learning never costs someone their edit
        log.debug("couldn't learn capture defaults from a move", exc_info=True)


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)
