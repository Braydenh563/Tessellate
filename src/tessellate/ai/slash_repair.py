"""A mistyped slash command put right, and the chips under a command's answer
(L-chat-853, L-chat-857; the owner, 2026-10-12: "There is no /recnt. Did you
mean /recent?" with the nearest as tappable chips, "Read as /recent 5." when
one reading is clearly right, and a bare command "never fails or guesses").

`near` is the one reader of a mistyped name: `slash.answer` words its result
and `chips` offers it, so the sentence and the chips cannot name different
commands. A chip is the whole line to send, the argument included.
"""

from __future__ import annotations

from datetime import datetime

from rapidfuzz.distance import DamerauLevenshtein
from sqlalchemy.orm import Session

from tessellate.ai import slash_extra
from tessellate.ai.slash_more import _newest, note_title, tag_counts

#: How many names a slip is offered.
OFFERED = 3
#: A slip this long with one name a keystroke away is that name; a shorter
#: one ("/to", "/mad") could be the start of several, so it is only offered.
SURE_FROM = 5

_SPANS = ("today", "yesterday", "this week", "last week")
#: What a bare command offers to tap: fixed examples, or a word the notebook
#: fills in (`_filled`).
_EXAMPLES = {
    "made": [f"/made {span}" for span in _SPANS],
    "edited": [f"/edited {span}" for span in _SPANS],
    "list": [f"/list {kind}" for kind in dict.fromkeys(slash_extra.LIST_KINDS.values()) if kind != "meetings"],
    "calc": ["/calc 15 * 80 / 100"],
}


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


def _filled(session: Session, name: str) -> list[str]:
    if name in ("find", "with"):
        return [f"/{name} {tag}" for tag, _ in tag_counts(session).most_common(1)]
    if name == "open":
        return [f"/open {title}" for title in (note_title(row.content or "") for row in _newest(session, limit=2)) if title]
    return []


def chips(session: Session, name: str, arg: str, names: list[str], now: datetime) -> list[str]:
    """The lines to tap under a typed command's answer: the nearest names for
    a slip (the argument rides along), the examples for a bare command."""
    if name not in names:
        found = near(name, names)
        if sure(name, names):
            return []
        return [f"/{n} {arg}".strip() for n in found] or ["/help"]
    if arg:
        return []
    return _EXAMPLES.get(name) or _filled(session, name)
