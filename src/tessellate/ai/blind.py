"""Blind A and B model comparison (L-chat-822): the rules, apart from the routes.

Two installed models answer one prompt; the pair is shuffled so the reader sees "A" and "B" with no names, votes,
and only then learns which was which. Votes are kept as a short list in a preference and added up per model.
Everything runs on the local model server; nothing leaves this computer.
"""

from __future__ import annotations

import random
import secrets
import threading

from tessellate.ai import presets

PREF = "blind_votes"
#: The votes kept (oldest fall off) and the rounds waiting for a vote.
MAX_VOTES = 500
MAX_PENDING = 40
NOTE_LIMIT = 300

#: Sample prompts, grouped so a first comparison needs no typing. Plain questions: nothing here needs the notebook.
SAMPLE_PROMPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Explaining", (
        "Explain how a heat pump works to a ten-year-old.",
        "Why does the moon show the same face to the earth?",
        "What is the difference between a loan's interest rate and its APR?",
    )),
    ("Writing", (
        "Rewrite this to sound warmer and shorter: 'Your request has been received and will be processed in due course.'",
        "Write a two-sentence reminder to a neighbour about a shared fence repair.",
        "Give three titles for a note about planning a small vegetable garden.",
    )),
    ("Reasoning", (
        "A train leaves at 9:40 and the trip takes 2 hours 35 minutes. When does it arrive, and how do you know?",
        "I have a meeting every second Tuesday starting 6 January 2026. List the next four dates.",
        "Which is better for a notebook, tags or folders? Argue both sides in four lines, then pick one.",
    )),
    ("Organising", (
        "Sort these into groups and name each group: apples, a tax receipt, pears, a dentist booking, a bank letter, plums.",
        "Turn this into a checklist: buy stamps, call the plumber, renew the passport, water the plants.",
    )),
)

_lock = threading.Lock()
_pending: dict[str, dict] = {}


def groups() -> list[dict]:
    return [{"name": name, "prompts": list(prompts)} for name, prompts in SAMPLE_PROMPTS]


#: What a column's length asks for. The presets' own hints talk about notes, which these prompts have none of.
_LENGTH_ASKS = {"quick": "Answer in one or two sentences.", "detailed": "Answer thoroughly, explaining your reasoning."}


def lengths() -> list[dict]:
    return [{"id": mode.id, "label": mode.label} for mode in presets.MODES.values()]


def messages(prompt: str, note: str, length: str) -> list[dict]:
    asked = " ".join(filter(None, (_LENGTH_ASKS.get(length), note.strip()[:NOTE_LIMIT])))
    head = [{"role": "system", "content": asked}] if asked else []
    return head + [{"role": "user", "content": prompt}]


def shuffled(first, second, rng: random.Random | None = None) -> list:
    """The two columns in a random order: the first is shown as A."""
    pair = [first, second]
    (rng or random).shuffle(pair)
    return pair


def open_round(prompt: str, a_model: str, b_model: str) -> str:
    """Remember which model sits behind A and B and hand back the round's token."""
    token = secrets.token_urlsafe(9)
    with _lock:
        while len(_pending) >= MAX_PENDING:
            _pending.pop(next(iter(_pending)))
        _pending[token] = {"a": a_model, "b": b_model, "prompt": prompt}
    return token


def peek(token: str) -> dict | None:
    with _lock:
        return _pending.get(token)


def close_round(token: str, choice: str) -> dict | None:
    """The vote: the round leaves the waiting list (a round votes once) and the names come out."""
    with _lock:
        row = _pending.pop(token, None)
    if row is None:
        return None
    return {"id": token, "a_model": row["a"], "b_model": row["b"], "choice": choice, "prompt": row["prompt"][:200]}


def tally(votes: list[dict]) -> list[dict]:
    """Wins, losses and ties per model, best first."""
    rows: dict[str, dict] = {}

    def row(model: str) -> dict:
        return rows.setdefault(model, {"model": model, "wins": 0, "losses": 0, "ties": 0})

    for vote in votes:
        a, b, choice = vote.get("a_model"), vote.get("b_model"), vote.get("choice")
        if not a or not b:
            continue
        if choice == "tie":
            row(a)["ties"] += 1
            row(b)["ties"] += 1
        elif choice in ("a", "b"):
            won, lost = (a, b) if choice == "a" else (b, a)
            row(won)["wins"] += 1
            row(lost)["losses"] += 1
    return sorted(rows.values(), key=lambda r: (-(r["wins"] - r["losses"]), -r["wins"], r["model"]))
