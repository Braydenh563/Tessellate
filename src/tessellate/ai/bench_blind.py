"""Blind A and B: two models answer one prompt, the person votes, then sees which was which (L-chat-822).

The bench (`ai/bench.py`) scores filing, citations and tool calls, which a
machine can mark. Whether an answer reads well is not one of those, so this
asks the person: two columns, each a model and a response length (the `MODES`
picker) and an optional instruction, answer the same prompt; the answers are
shown as A and B in a random order and the names stay hidden until the vote.
The tally is kept in the data folder beside `bench.json`, so it outlasts a
restart and the next comparison can show it.

Nothing here reaches past the configured provider: the answers come from the
same `provider.chat` every chat turn uses, with the column's preset.
"""

from __future__ import annotations

import json
import random
import secrets
import threading
from pathlib import Path

from tessellate.ai import presets
from tessellate.core.atomic_io import atomic_write_text

#: Sample prompts by what they test, so a comparison can start without
#: inventing one. Short and general: they must make sense on any notebook.
SAMPLES: dict[str, tuple[str, ...]] = {
    "Writing": (
        "Rewrite this so it reads clearly: the meeting got moved because of the thing with the room so now its thursday.",
        "Write a two-line reminder to water the plants while I am away.",
    ),
    "Explaining": (
        "Explain compound interest to someone who has never borrowed money.",
        "What is the difference between a list and a set, in plain words?",
    ),
    "Planning": (
        "Plan a quiet Saturday with one errand, one walk and one hour of reading.",
        "Break 'tidy the garage' into five small steps.",
    ),
    "Reasoning": (
        "A train leaves at 9:40 and the trip takes 2 hours 35 minutes. When does it arrive?",
        "I have three meetings of 50 minutes with 10 minutes between them, starting at 1pm. When am I free?",
    ),
}

SLOTS = ("A", "B")
PICKS = ("A", "B", "tie")
#: A comparison nobody votes on is dropped after this many newer ones.
KEEP = 20
MAX_PROMPT = 2000
MAX_INSTRUCTION = 600

_lock = threading.Lock()
_open: dict[str, dict] = {}


class BlindError(ValueError):
    """A request this cannot run: said to the person as it stands."""


def _column(raw: dict) -> dict:
    model = str(raw.get("model") or "").strip()
    if not model:
        raise BlindError("Pick a model for each column.")
    mode = str(raw.get("mode") or presets.DEFAULT_MODE)
    if mode not in presets.MODES:
        mode = presets.DEFAULT_MODE
    instruction = str(raw.get("instruction") or "").strip()[:MAX_INSTRUCTION]
    return {"model": model, "mode": mode, "instruction": instruction}


def _messages(prompt: str, column: dict) -> list[dict]:
    messages = []
    if column["instruction"]:
        messages.append({"role": "system", "content": column["instruction"]})
    messages.append({"role": "user", "content": prompt})
    return messages


def _answer(provider, prompt: str, column: dict) -> str:  # noqa: ANN001
    try:
        reply = provider.chat(column["model"], _messages(prompt, column), mode=column["mode"])
    except Exception as exc:  # noqa: BLE001  # one column failing still shows the other
        return f"This model did not answer: {exc}"
    return (reply.get("content") or "").strip() or "This model gave an empty answer."


def compare(provider, prompt: str, columns: list[dict], rng: random.Random | None = None) -> dict:  # noqa: ANN001
    """Both columns answer `prompt`; the answers come back as A and B, names hidden."""
    prompt = (prompt or "").strip()[:MAX_PROMPT]
    if not prompt:
        raise BlindError("Write a prompt, or pick a sample.")
    if len(columns) != 2:
        raise BlindError("A comparison needs two columns.")
    picked = [_column(c) for c in columns]
    answers = [_answer(provider, prompt, c) for c in picked]
    order = [0, 1]
    (rng or random.SystemRandom()).shuffle(order)
    token = secrets.token_urlsafe(12)
    with _lock:
        _open[token] = {"columns": [picked[i] for i in order]}
        while len(_open) > KEEP:
            _open.pop(next(iter(_open)))
    return {"id": token, "answers": [{"slot": SLOTS[n], "text": answers[i]} for n, i in enumerate(order)]}


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"models": {}, "votes": 0}
    return data if isinstance(data, dict) and isinstance(data.get("models"), dict) else {"models": {}, "votes": 0}


def _apply(path: Path, models_by_slot: list[str], pick: str, step: int) -> dict:
    """Add (`step` 1) or take back (`step` -1) one vote; a count never goes below zero."""
    tally = _read(path)
    models = tally["models"]
    if pick == "tie":
        moves = [(name, "ties") for name in models_by_slot]
    else:
        won = SLOTS.index(pick)
        moves = [(models_by_slot[won], "wins"), (models_by_slot[1 - won], "losses")]
    for name, key in moves:
        row = models.setdefault(name, {"wins": 0, "losses": 0, "ties": 0})
        row[key] = max(0, int(row.get(key, 0)) + step)
    tally["votes"] = max(0, int(tally.get("votes", 0)) + step)
    atomic_write_text(path, json.dumps(tally, indent=1))
    return tally


def _checked(models_by_slot: list[str], pick: str) -> None:
    if pick not in PICKS:
        raise BlindError("Vote A, B or a tie.")
    if len(models_by_slot) != 2 or not all(isinstance(m, str) and m for m in models_by_slot):
        raise BlindError("A vote names the two models it was between.")


def vote(path: Path, token: str, pick: str) -> dict:
    """Record `pick` for comparison `token` and reveal both columns.
    `vote` in the answer is what Undo hands back to `retract` (and Redo to `recast`)."""
    if pick not in PICKS:
        raise BlindError("Vote A, B or a tie.")
    with _lock:
        held = _open.pop(token, None)
    if held is None:
        raise BlindError("That comparison is gone: run it again to vote.")
    columns = held["columns"]
    names = [column["model"] for column in columns]
    with _lock:
        tally = _apply(path, names, pick, 1)
    return {
        "revealed": [{"slot": SLOTS[n], **column} for n, column in enumerate(columns)],
        "pick": pick,
        "vote": {"models": names, "pick": pick},
        "tally": standings(tally),
    }


def retract(path: Path, models_by_slot: list[str], pick: str) -> dict:
    """Undo of a vote: take its counts back off the tally."""
    _checked(models_by_slot, pick)
    with _lock:
        return {"tally": standings(_apply(path, models_by_slot, pick, -1))}


def recast(path: Path, models_by_slot: list[str], pick: str) -> dict:
    """Redo of a vote: count it again."""
    _checked(models_by_slot, pick)
    with _lock:
        return {"tally": standings(_apply(path, models_by_slot, pick, 1))}


def standings(tally: dict) -> list[dict]:
    """Models by votes won, most first; a tie counts half."""
    rows = []
    for name, row in (tally.get("models") or {}).items():
        wins, losses, ties = (int(row.get(k, 0)) for k in ("wins", "losses", "ties"))
        total = wins + losses + ties
        rows.append({"model": name, "wins": wins, "losses": losses, "ties": ties,
                     "share": round((wins + ties / 2) / total, 3) if total else None})
    rows.sort(key=lambda r: (-(r["share"] or 0), -(r["wins"] + r["losses"] + r["ties"]), r["model"]))
    return rows


def summary(path: Path) -> dict:
    """The sample prompts, the response lengths a column can pick and the tally so far."""
    tally = _read(path)
    return {
        "samples": [{"group": group, "prompts": list(prompts)} for group, prompts in SAMPLES.items()],
        "modes": [{"id": m.id, "label": m.label} for m in presets.MODES.values()],
        "standings": standings(tally),
        "votes": int(tally.get("votes", 0)),
    }
