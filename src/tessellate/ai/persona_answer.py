"""A composed answer in the persona's voice, no model (the owner, 2026-12-07).

"Can the composer generate sentences and respond based on personas??" A model
is told the persona's prompt; the composer had only its register, so Coach, a
custom "Tired Wizard" and Atlas gave one answer word for word. Here the voice
`greeting_voice.voice_of` reads from the prompt and name (L-chat-291) opens the
answer and closes it: the first voice says the opening, the second (a blend
such as snarky and overachieving, or a tired pirate) the closing. Every voice
has a deep pool (`persona_voices`: "lots of variety") and lines built from
seeded parts (`persona_build`: "as diverse as the avatar procedural
generation"), walked in an order fixed by the chat and the persona so
consecutive turns do not repeat a line and two personas rarely start alike.
The lines carry no fact and never quote the prompt, so the notes' sentences
between them, and every citation, are the plain answer's. Atlas, the app's
own voice, adds nothing.
"""

from __future__ import annotations

import random
from collections.abc import Iterable

from tessellate.ai import persona_build as pb
from tessellate.ai import persona_voices as pv
from tessellate.ai.greeting_voice import Voice

#: How each voice opens an answer from the notes, alone (a blend draws from `pv.lines`).
OPEN: dict[str, tuple[str, ...]] = {name: pv.own("open", name) for name in pv.NAMES}

#: How each voice closes it.
CLOSE: dict[str, tuple[str, ...]] = {name: pv.own("close", name) for name in pv.NAMES}


def _order(kind: str, names: tuple[str, ...], who: str, key: str) -> list[str]:
    """The voice's lines for `kind` in the order a chat walks them: a hand
    line, then two built ones (`persona_build`), round from a start the key
    draws, so each chat and each persona starts somewhere else."""
    rng = random.Random(key)
    hand, made = list(pv.lines(kind, names)), list(pb.built(kind, names, who))
    rng.shuffle(hand)
    rng.shuffle(made)
    order = [line for j, first in enumerate(hand) for line in (first, *made[2 * j:2 * j + 2])]
    start = rng.randrange(len(order))
    return order[start:] + order[:start]


def _pick(order: list[str], turn: int, said: str) -> str:
    """The `turn`th line of `order`, stepping past a line the chat's recent
    answers already said."""
    for step in range(len(order)):
        line = order[(turn + step) % len(order)]
        if line not in said:
            return line
    return order[turn % len(order)]


def _repeats(opening: str, closing: str) -> bool:
    """Whether two lines say the same clause ("I cross-referenced it" opening and closing one reply)."""
    clauses = lambda line: {c.strip(" ,.!").lower() for c in line.replace(".", ",").split(",") if len(c.split()) >= 2}  # noqa: E731
    return bool(clauses(opening) & clauses(closing))


def dressed(text: str, voice: Voice, seed: str, *, lead: bool = True, turn: int = 0, said: Iterable[str] = (), signoff: bool = True, step: str = "") -> str:
    """`text` with the voice's opening line above it and its closing line under
    it; `lead=False` leaves the first paragraph first (a digest's count or who
    card reads it). A last paragraph that asks ("Want the steps?") stays last.
    `seed` (the chat) fixes the order the voice's lines come in and `turn`
    steps along it, skipping a line already in `said` (the recent answers).
    The opening comes one turn in three and the closing only when `signoff`
    (the person said thanks or bye); never the same clause twice. `step` is
    the persona's job line (`persona_next`), set after the answer."""
    names = tuple(n for n in voice.names if n in OPEN)
    if not names or not text.strip():
        return text
    key, recent = f"{seed}|{'+'.join(names)}|{voice.who}|{voice.mark}", "\n".join(said)
    opening = _pick(_order("open", names, voice.who, f"{key}|open"), turn, recent) if lead and turn % 3 == 0 else ""
    closing = _pick(_order("close", names, voice.who, f"{key}|close"), turn, recent) if signoff else ""
    if opening and closing and _repeats(opening, closing):
        closing = ""
    parts = [p for p in text.strip().split("\n\n") if p.strip()]
    asks = [parts.pop()] if len(parts) > 1 and parts[-1].rstrip().endswith("?") else []
    return "\n\n".join([*([opening] if opening else []), *parts, *([step] if step else []), *([closing] if closing else []), *asks])
