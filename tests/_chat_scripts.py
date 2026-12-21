"""Scripted multi-turn conversations (L-chat-1107, slice 1 of L-chat-669) over the owner-shaped notebook
(`_owner_asks.NOTES`): follow-ups, vague asks, slot questions, corrections, sign-offs, acts and in-app
features, each script asked turn by turn with the frames the app sent back, model off and model on.

A script is a block of lines `kind: ask | want | avoid`; a blank line starts the next one. `want` is
`_owner_asks.right`'s (`^` leads, `!none` one short line quoting no note), or `@act` for a card to
confirm, or `@open` for an app view opened. `python -m tests._chat_scripts` prints every turn and its
grade; `tests/test_chat_scripts_1107.py` holds the shares as floors that only rise.
"""

from __future__ import annotations

import json

from tests import _owner_asks

NOW = _owner_asks.NOW
NOTES = _owner_asks.NOTES

SCRIPTS = """
follow: when is my dentist appointment | 8 January
follow: how much will it cost | 180
follow: where is it | Smile Clinic
follow: who with | Patel
signoff: thanks | !none

slot: where am I staying in japan | Sakura
slot: for how long | 9 nights
slot: who am I going with | Jess
slot: when do I fly | 3 February

follow: what do I owe | Priya | Tom owes
follow: to who | Priya

follow: where do I work | Bean Scene
follow: and the pay? | 29.50
follow: what days | Tuesday

correct: when is my car service | 11 January
correct: where | Ultra Tune
correct: actually, when is the dentist | 8 January

follow: what are my job applications | PwC
follow: which is newest? | Deloitte

follow: how did my runs go | 2 runs
follow: which was fastest | 26 minutes|17 December
follow: how many runs | 2|two

correct: what's on this week | dated items|next seven days
correct: and next week | Mon 21 Dec|21 December

follow: how much have I spent on golf? | 240
follow: on clubs? | ^You spent 180|^180

follow: who is Tom? | Tom
follow: what does he owe me | 50

vague: hmm | !none
vague: what can you do | notes
vague: hey! whatcha doing?? | !none
vague: actually never mind | !none

act: remind me to call mum tomorrow | @act
act: make a note called packing list | @act
act: open the graph | @open
act: show my reminders | @open
act: search for golf | golf

signoff: good morning | Good morning
signoff: thanks, bye | !none
""".strip()


def scripts() -> list[list[dict]]:
    out = []
    for block in SCRIPTS.split("\n\n"):
        turns = []
        for line in block.strip().splitlines():
            kind, rest = line.split(": ", 1)
            ask, want, *avoid = [part.strip() for part in rest.split(" | ")]
            turns.append({"kind": kind, "ask": ask, "want": want.split("|"), "avoid": avoid[0].split("|") if avoid else []})
        out.append(turns)
    return out


def ask(client, question: str, history: list[dict]) -> dict:
    """One turn: the answer's text, its frame and the event types it sent."""
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return {
        "text": "".join(e.get("delta", "") for e in events if e.get("type") == "answer"),
        "frame": next((e["frame"] for e in events if e.get("type") == "frame"), None),
        "types": {e.get("type") for e in events},
        "navigate": any(e.get("type") in ("navigate", "open", "action") or e.get("navigate") or e.get("route") for e in events),
    }


def right(turn: dict, got: dict) -> bool:
    if turn["want"] == ["@act"]:
        return "act" in got["types"]
    if turn["want"] == ["@open"]:
        return got["navigate"] or got["text"].startswith("Opening")
    return _owner_asks.right(turn, got["text"])


def run(client, session) -> list[dict]:
    from tessellate.entry import manager

    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()
    rows = []
    for script in scripts():
        history: list[dict] = []
        for turn in script:
            got = ask(client, turn["ask"], history[-4:])
            history.append({"question": turn["ask"], "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})})
            rows.append({**turn, "text": got["text"], "right": right(turn, got)})
    return rows


def scores(rows: list[dict]) -> dict[str, tuple[int, int]]:
    kinds: dict[str, tuple[int, int]] = {}
    for row in rows:
        good, total = kinds.get(row["kind"], (0, 0))
        kinds[row["kind"]] = (good + row["right"], total + 1)
    return kinds
