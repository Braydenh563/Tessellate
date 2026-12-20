"""Small talk in the persona's voice, no model (the owner 2026-12-13: a Tired
Wizard answered "hii" with "Hii. How is your day going?").

A hello, thanks, "how are you" and goodbye each get lines built from the
persona's own parts (`persona_voices`: interjection, welcome, address, what it
did, sign-off), never the person's spelling back, one address at most, and
the next asks a greeting offers. Atlas, and personas off, have none: the
composer's own replies stand. The model is told the same in one line
(`MODEL_LINE`, decision 75 parity).
"""

from __future__ import annotations

import re

from functools import cache

from tessellate.ai import address
from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import persona_build as pb
from tessellate.ai import persona_clock
from tessellate.ai import persona_voices as pv
from tessellate.ai import phrasing

#: The social kinds (`composer_smalltalk.social_kind`) a persona answers itself.
KINDS = ("greeting", "morning", "thanks", "how", "bye")
#: What a greeting asks next: the persona's welcome ends on one of these.
ASKS = ("What shall we look up?", "Where shall we start?", "What are we looking for today?", "What is on your mind?")
#: Each kind's frames: `I` interjection, `H` welcome, `a` address, `c` what the
#: persona just did, `B` sign-off, `Q` an ask. Never a comma before a full stop,
#: never two addresses (`tests/test_greeting_grammar_pg.py`).
FRAMES = {
    "greeting": ("{H}, {a}. {Q}", "{I}. {H}. {Q}", "{H}. {Q}"),
    "thanks": ("Any time, {a}.", "Glad to help, {a}.", "{I}. Happy to help. {Q}", "{I}. Any time."),
    "how": ("Well enough, {a}. I {c}. How are you?", "{I}, not bad. I {c}. And you?", "{I}. I {c}, but I am here. How about you?"),
    "bye": ("{B}, {a}.", "{I}. {B}.", "{B}. Your notes will keep.", "{I}. Your notes will keep."),
}
#: The model's line: a persona's small talk in its voice, never the person's spelling.
MODEL_LINE = "For small talk, reply in one or two short lines in your persona's voice; do not repeat how the user spelled it."


def _known(names) -> tuple[str, ...]:  # noqa: ANN001
    return tuple(n for n in names if n in pv.ROLES or n in pv.MOODS)


def _ended(text: str) -> bool:
    return text.rstrip()[-1:] in ".?"


#: What makes a sign-off a farewell: "Huddle up." and "Go get it." are rally cries, said at the start of work, not at a goodbye (L-chat-802).
FAREWELL = re.compile(
    r"\b(?:until|see you|take care|farewell|good ?bye|bye|later|rest|safe|so long|find me|call on me|come back|that is all|that's all|"
    r"we are done|good night|goodnight|off i go|go well|good luck|next time|signing off|fair winds|be well|peace|adieu|ta-ta|cheerio|"
    r"parting|depart|leave you|until we meet|dismissed|class dismissed|over and out)\b", re.I)


def _slots(known: tuple[str, ...], pick: int = 0) -> dict[str, tuple[str, ...]]:
    """The blend's parts: the first voice's interjection and what it did, the
    role's welcome, the role's address (one per chat: `pick`) and sign-off."""
    _me, mine, theirs = pb._records(known, "open")
    role = pv.ROLES.get(known[-1]) or pv.ROLES.get(known[0]) or theirs
    return {
        "I": pb._parts(mine, "i"),
        "H": tuple(dict.fromkeys((*pb._parts(role, "hello"), *pb._parts(mine, "hello")))),
        #: "you" alone is no address after a comma ("any time, you").
        "a": (lambda own: own[pick % len(own):][:1] if own else ())(tuple(a for a in pb._parts(theirs, "a") if a.lower() != "you")),
        "c": pb._parts(mine, "c"),
        "B": tuple(b for b in pb._parts(theirs, "b") if FAREWELL.search(b)),
        "Q": ASKS,
    }


def _filled(frame: str, pick: dict[str, str]) -> str:
    """`frame` filled, or "" when it would call you twice or put a comma after a question."""
    welcome = pick.get("H", "")
    #: "Greetings, human" already calls you something: no second address after it.
    if "a" in pick and welcome and address.addressed(welcome):
        return ""
    #: A welcome that asks ("Is it morning?") is its own sentence: no address after it.
    if welcome and _ended(welcome):
        if "{H}," in frame:
            return ""
        frame = frame.replace("{H}.", "{H}")
    said = frame.format(**pick)
    #: "Dude, any time, buddy": an interjection that calls you something is the one address.
    return "" if address.addressed(address.unaddressed(said)) else said


@cache
def lines(kind: str, names: tuple[str, ...], pick: int = 0) -> tuple[str, ...]:
    """Every line the blend `names` can say for `kind` (none for Atlas), calling you by its `pick`th address."""
    known = _known(names)
    if not known:
        return ()
    parts = _slots(known, pick)
    out: dict[str, None] = {}
    for frame in FRAMES["greeting" if kind == "morning" else kind]:
        keys = [k for k in parts if "{" + k + "}" in frame]
        if any(not parts[k] for k in keys):
            continue
        for i in range(max(len(parts[k]) for k in keys)):
            if said := _filled(frame, {k: parts[k][(i + j) % len(parts[k])] for j, k in enumerate(keys)}):
                out[said] = None
    return tuple(out)


def line(kind: str, names, key: str, recent=(), seed: str = "", hour: int | None = None) -> str:  # noqa: ANN001
    """One line for a `kind` of small talk in this voice, unlike the last
    replies in `recent`; "" for a kind it has none for, or no persona. The
    chat (`seed`) fixes the one address it uses and `hour` which sign-offs are
    true now (`persona_clock`, L-chat-768)."""
    if kind not in KINDS:
        return ""
    pick = sum(map(ord, seed or ""))
    pool = persona_clock.keep(lines(kind, tuple(names), pick), hour)
    return "" if not pool else phrasing.choose(pool, f"persona-talk:{kind}:{key}", list(recent), seed)


def welcome(names, hour: int, key: str, recent=(), seed: str = "") -> str:  # noqa: ANN001
    """The persona's welcome for the time of day ("Ah, apprentice. Good
    morning."), to open a written hello whose day's facts follow; "" with no persona."""
    known = _known(names)
    if not known:
        return ""
    slot = gc.slot_for(hour)
    #: Whole sentences, never a question: the day's facts and an ask follow it.
    heads = list(dict.fromkeys(line for n in dict.fromkeys((known[0], known[-1])) for line in (*tables.SLOTS[n][slot], *tables.ANY[n]) if not line.endswith("?")))
    return phrasing.choose(heads, f"persona-welcome:{key}", list(recent), seed)


def asks(names, seed: str = "") -> list[str]:  # noqa: ANN001
    """Three things to ask next after a persona's hello: its welcome asks are
    general, so these are the notebook's own plain starters, in a fixed order per chat."""
    if not _known(names):
        return []
    pool = ["What did I write this week?", "What is due soon?", "Summarise my latest note.", "What have I saved recently?"]
    start = sum(map(ord, seed)) % len(pool)
    return [pool[(start + i) % len(pool)] for i in range(3)]
