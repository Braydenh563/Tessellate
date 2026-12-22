"""Suggestion pacing: how often each kind of suggestion is shown (L-general-2321).

Learns from accepts, dismisses and the "Less of this" / "More of this"
buttons on a suggestion card, decayed. Quiet hours are the hours in which
suggestions were shown and ignored. Pure arithmetic: no model.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt_store as store

NAME = "pacing"
#: A "less"/"more" press is a stronger word than one dismiss.
WEIGHTS = {"accept": 1.0, "dismiss": -1.0, "more": 2.0, "less": -2.0}
#: Least ignored suggestions in an hour before it counts as quiet.
QUIET_MIN = 3
RATE_RANGE = (0.2, 1.5)
EMPTY: dict = {"events": []}


def record(data_dir: Path, kind: str, action: str, now: datetime, private: bool = False) -> bool:
    """Write one decision about a suggestion of `kind`; False when refused."""
    if action not in WEIGHTS or not store.allow(data_dir, private):
        return False
    data = store.read(data_dir, NAME, {"events": []})
    data["events"].append({"kind": kind, "action": action, "at": now.isoformat(), "hour": now.hour})
    data["events"] = data["events"][-500:]
    store.write(data_dir, NAME, data)
    return True


def rate(data_dir: Path, kind: str, now: datetime) -> float:
    """1.0 is the default pace; below shows fewer of `kind`, above more. Off switch: 1.0."""
    if not store.is_on(data_dir):
        return 1.0
    data = store.read(data_dir, NAME, {"events": []})
    score = sum(
        WEIGHTS[e["action"]] * store.decay(1.0, e["at"], now)
        for e in data["events"]
        if e["kind"] == kind and e["action"] in WEIGHTS
    )
    low, high = RATE_RANGE
    return round(min(high, max(low, 1.0 + score / 8.0)), 3)


def quiet_hours(data_dir: Path, now: datetime) -> list[int]:
    """Hours in which most decayed suggestions were dismissed or pressed "less", not accepted."""
    if not store.is_on(data_dir):
        return []
    tally: dict[int, list[float]] = {}
    for e in store.read(data_dir, NAME, {"events": []})["events"]:
        slot = tally.setdefault(int(e["hour"]), [0.0, 0.0])
        slot[0 if e["action"] in ("accept", "more") else 1] += store.decay(1.0, e["at"], now)
    return sorted(h for h, (good, bad) in tally.items() if bad >= QUIET_MIN and bad > 2 * good)


def is_quiet(data_dir: Path, now: datetime) -> bool:
    return now.hour in quiet_hours(data_dir, now)


def list_items(data_dir: Path, now: datetime) -> list[dict]:
    """One row per kind: what was learned and why, for the registry."""
    kinds = sorted({e["kind"] for e in store.read(data_dir, NAME, {"events": []})["events"]})
    rows = [
        {
            "id": k,
            "label": f"Suggestions: {k}",
            "value": rate(data_dir, k, now),
            "why": "From your accepts, dismisses and Less / More presses.",
        }
        for k in kinds
    ]
    hours = quiet_hours(data_dir, now)
    if hours:
        rows.append(
            {
                "id": "quiet-hours",
                "label": "Quiet hours",
                "value": hours,
                "why": "Suggestions shown in these hours were mostly ignored.",
            }
        )
    return rows


def edit(data_dir: Path, kind: str, rate_value: float, now: datetime) -> None:
    """Pin the pace of `kind`: drop its history and write one event that lands on the value."""
    remove(data_dir, kind)
    low, high = RATE_RANGE
    target = min(high, max(low, float(rate_value)))
    data = store.read(data_dir, NAME, {"events": []})
    steps = round((target - 1.0) * 8.0 / 2.0)
    for _ in range(abs(steps)):
        data["events"].append(
            {
                "kind": kind,
                "action": "more" if steps > 0 else "less",
                "at": now.isoformat(),
                "hour": -1,
            }
        )
    store.write(data_dir, NAME, data)


def remove(data_dir: Path, kind: str) -> None:
    data = store.read(data_dir, NAME, {"events": []})
    if kind == "quiet-hours":
        data["events"] = [e for e in data["events"] if e["hour"] < 0]
    else:
        data["events"] = [e for e in data["events"] if e["kind"] != kind]
    store.write(data_dir, NAME, data)


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)
