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
#: How a kind is said on Settings; one not listed is shown as it is.
KIND_WORDS = {
    "insight": "patterns",
    "link": "links",
    "link_type": "link types",
    "merge": "name merges",
    "resurface": "old notes",
    "tag": "tags",
    "tension": "contradictions",
}
#: A "less"/"more" press is a stronger word than one dismiss.
WEIGHTS = {"accept": 1.0, "dismiss": -1.0, "more": 2.0, "less": -2.0}
#: Least ignored suggestions in an hour before it counts as quiet.
QUIET_MIN = 3
RATE_RANGE = (0.2, 1.5)
#: The registry row for quiet hours; hours the person set are kept under "quiet".
QUIET = "quiet-hours"
EMPTY: dict = {"events": []}


def record(data_dir: Path, kind: str, action: str, now: datetime, private: bool = False, ref: int | None = None) -> bool:
    """Write one decision about a suggestion of `kind`; False when refused. `ref` is the correction it came from."""
    if action not in WEIGHTS or not store.allow(data_dir, private):
        return False
    data = store.read(data_dir, NAME, {"events": []})
    event = {"kind": kind, "action": action, "at": now.isoformat(), "hour": now.hour}
    data["events"].append(event if ref is None else {**event, "ref": ref})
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


def forget(data_dir: Path, kind: str, action: str, ref: int | None = None) -> None:
    """Take back the newest matching event: its decision was undone. Only the one `ref` made, when given."""
    data = store.read(data_dir, NAME, {"events": []})
    for i in range(len(data["events"]) - 1, -1, -1):
        event = data["events"][i]
        if (event["kind"], event["action"], event.get("ref")) == (kind, action, ref):
            del data["events"][i]
            store.write(data_dir, NAME, data)
            return


def quiet_hours(data_dir: Path, now: datetime) -> list[int]:
    """The hours the person set, else those in which most decayed suggestions were
    dismissed or pressed "less", not accepted."""
    if not store.is_on(data_dir):
        return []
    data = store.read(data_dir, NAME, {"events": []})
    if "quiet" in data:
        return data["quiet"]
    tally: dict[int, list[float]] = {}
    for e in data["events"]:
        if int(e["hour"]) < 0:  # a pinned pace, not something ignored at a time of day
            continue
        slot = tally.setdefault(int(e["hour"]), [0.0, 0.0])
        slot[0 if e["action"] in ("accept", "more") else 1] += store.decay(1.0, e["at"], now)
    return sorted(h for h, (good, bad) in tally.items() if bad >= QUIET_MIN and bad > 2 * good)


def is_quiet(data_dir: Path, now: datetime) -> bool:
    return now.hour in quiet_hours(data_dir, now)


def list_items(data_dir: Path, now: datetime) -> list[dict]:
    """One row per kind: what was learned and why, for the registry."""
    data = store.read(data_dir, NAME, {"events": []})
    kinds = sorted({e["kind"] for e in data["events"]})
    rows = [
        {
            "id": k,
            "label": f"Suggestions: {KIND_WORDS.get(k, k)}",
            "value": rate(data_dir, k, now),
            #: A pace typed on the Adapt page is theirs until their own answers move it.
            "why": "Set by you." if all(e.get("set") for e in data["events"] if e["kind"] == k) else "From your accepts, dismisses and Less / More presses.",
        }
        for k in kinds
    ]
    hours = quiet_hours(data_dir, now)
    if hours or "quiet" in data:
        rows.append(
            {
                "id": QUIET,
                "label": "Quiet hours",
                "value": ", ".join(f"{h:02d}:00" for h in hours) or "none",
                "why": "Set by you." if "quiet" in data else "Suggestions shown in these hours were mostly ignored.",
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
                "set": True,
            }
        )
    store.write(data_dir, NAME, data)


def set_quiet(data_dir: Path, hours: list[int]) -> None:
    """The person's own quiet hours; an empty list means never quiet."""
    data = store.read(data_dir, NAME, {"events": []})
    data["quiet"] = sorted({int(h) for h in hours if 0 <= int(h) <= 23})
    store.write(data_dir, NAME, data)


def remove(data_dir: Path, kind: str) -> None:
    data = store.read(data_dir, NAME, {"events": []})
    if kind == QUIET:
        # Forget the times of day, not the decisions: the pace of each kind stays.
        data.pop("quiet", None)
        data["events"] = [{**e, "hour": -1} for e in data["events"]]
    else:
        data["events"] = [e for e in data["events"] if e["kind"] != kind]
    store.write(data_dir, NAME, data)


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)
