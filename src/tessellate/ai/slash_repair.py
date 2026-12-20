"""A mistyped slash command put right, and the chips under a command's answer
(L-chat-853; the owner, 2026-10-12: "There is no /recnt. Did you
mean /recent?" with the nearest as tappable chips, "Read as /recent 5." when
one reading is clearly right).

`near` is the one reader of a mistyped name: `slash.answer` words its result
and `chips` offers it, so the sentence and the chips cannot name different
commands. A chip is the whole line to send, the argument included.
"""

from __future__ import annotations

from datetime import datetime

from rapidfuzz.distance import DamerauLevenshtein
from sqlalchemy.orm import Session

from tessellate.ai import slash_extra

#: How many names a slip is offered.
OFFERED = 3
#: A slip this long with one name a keystroke away is that name; a shorter
#: one ("/to", "/mad") could be the start of several, so it is only offered.
SURE_FROM = 5


def near(typed: str, names: list[str]) -> list[str]:
    """The command names `typed` is a slip of, nearest first: a keystroke
    away (two in a long name), or the start of."""
    scored = []
    for name in names:
        slips = DamerauLevenshtein.distance(typed, name)
        if slips <= (2 if len(name) >= 8 else 1) or (len(typed) >= 2 and name.startswith(typed)):
            scored.append((slips, name))
    return [name for _, name in sorted(scored)[:OFFERED]]


def sure(typed: str, names: list[str]) -> str | None:
    """The one name `typed` clearly is, when it can be run here: never a
    sentence command, which the turn answers, not the registry."""
    found = near(typed, names)
    if len(found) == 1 and len(typed) >= SURE_FROM and found[0] not in slash_extra.SAID:
        return found[0]
    return None


def asked(names: list[str]) -> str:
    """"/todo", "/todo or /tools", "/today, /todo or /tools"."""
    said = [f"/{name}" for name in names]
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} or {said[-1]}"


def chips(session: Session, name: str, arg: str, names: list[str], now: datetime) -> list[str]:
    """The lines to tap under a typed command's answer: the nearest names for
    a slip (the argument rides along)."""
    if name not in names:
        found = near(name, names)
        if sure(name, names):
            return []
        return [f"/{n} {arg}".strip() for n in found] or ["/help"]
    return []
