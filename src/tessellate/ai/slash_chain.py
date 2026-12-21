"""Inferred commands said out loud, and several in one question (L-chat-1111).

The owner, 2026-10-12: a phrase that could mean several commands says which it
picked and offers the others, and a question that needs several tools runs them
in order, each result under its own head, tied together in one line of prose.

    which pinned notes have no tags      Read as /untagged. It could also mean /pinned.  [/pinned]
    show my open todos and my pinned notes
                                         Two answers, in the order asked: /todo, then /pinned.

A leaf over `slash.py`: it only reads the registry and runs its commands, so a
chained answer is the same text the typed command gives. A clause the composer
answers on its own ("what did I write today") is read here only inside a chain
(`_CLAUSES`), where the composer would have answered just the first half.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import slash, slash_extra, slash_table

#: Where one question becomes two: "and", "then", a comma or a semicolon, only before
#: a word that starts a request, so "notes with no tags and no links" stays one.
_SPLIT = re.compile(
    r"\s*(?:[,;]\s*(?:and\s+)?(?:then\s+|also\s+)?|\s+and\s+(?:then\s+|also\s+)?|\s+then\s+|\s+plus\s+)"
    r"(?=(?:what|whats|what's|which|show|list|give|how|any|do|are|find|my|pick)\b)",
    re.I,
)
_END = r"\W*$"
#: The lists the composer answers alone, read as their command inside a chain.
_CLAUSES = (
    ("today", re.compile(r"^what did i (?:write|make|add) today" + _END, re.I)),
    ("yesterday", re.compile(r"^what did i (?:write|make|add) yesterday" + _END, re.I)),
    ("thisweek", re.compile(r"^what did i (?:write|make|add) this week" + _END, re.I)),
    ("due", re.compile(r"^(?:what(?:'s| is| are)?|whats|show(?: me)?|any(?:thing)?)\b(?:\s+\w+){0,3}?\s+(?:over)?due(?: today| now| this week)?" + _END, re.I)),
    ("tags", re.compile(r"^(?:what|show|list)\b.*\bmy tags" + _END, re.I)),
    ("categories", re.compile(r"^(?:what|show|list)\b.*\bmy categories" + _END + r"|^what categories do i have" + _END, re.I)),
    ("count", re.compile(r"^how many notes do i have" + _END, re.I)),
    ("recent", re.compile(r"^(?:show|what are|list|give)\b.*\bmy (?:recent|newest|latest) notes" + _END, re.I)),
    ("stats", re.compile(r"^(?:show(?: me)? )?(?:my )?stats" + _END, re.I)),
)
#: Commands that make or open something, or that the turn answers as a sentence, are never chained.
_UNCHAINED = set(slash_table.MAKE) | set(slash_extra.SAID) | {"tools", "help", "calc"}
_COUNTS = {2: "Two", 3: "Three", 4: "Four"}


def readings(text: str) -> list[tuple[str, str]]:
    """Every command an ordinary sentence could be, in the registry's order, one per name."""
    said = " ".join((text or "").split())
    found: dict[str, str] = {}
    for name, pattern in slash._INFERRED:
        hit = pattern.search(said)
        if hit and name not in found:
            found[name] = hit.group(1) if hit.re.groups and hit.group(1) else ""
    return list(found.items())


def others(text: str) -> list[str]:
    """The other commands an inferred sentence could mean, as lines to tap; none when it has one reading."""
    read = slash.infer(text)
    if read is None:
        return []
    return [f"/{name} {arg}".rstrip() for name, arg in readings(text) if name != read[0]]


def _clause(text: str) -> tuple[str, str] | None:
    read = slash.infer(text)
    if read is None:
        read = next(((name, "week" if "week" in text.lower() and name == "due" else "") for name, pattern in _CLAUSES if pattern.search(text)), None)
    return read if read and read[0] not in _UNCHAINED else None


def chain(text: str) -> list[tuple[str, str]] | None:
    """The commands a question of several parts asks for, in order; None unless every part is one.
    A part with no request word of its own borrows the first part's ("show my todos and my pinned notes")."""
    parts = [p.strip(" ,;.?!") for p in _SPLIT.split(" ".join((text or "").split()))]
    if len(parts) < 2 or len(parts) > len(_COUNTS) + 1:
        return None
    lead = parts[0].split(" ", 1)[0]
    reads = []
    for part in parts:
        read = _clause(part) or (_clause(f"{lead} {part}") if part.lower().startswith("my ") else None)
        if read is None or read in reads:
            return None
        reads.append(read)
    return reads


#: A chained answer's head per command: short, since the command it ran follows it.
_HEADS = {
    "today": "Written today", "yesterday": "Written yesterday", "thisweek": "Written this week", "due": "Due",
    "tags": "Your tags", "categories": "Your categories", "count": "How many notes", "recent": "Newest notes",
    "stats": "Statistics", "untagged": "Notes with no tags", "pinned": "Pinned notes", "starred": "Pinned notes",
    "oldest": "Oldest notes", "todo": "Open checkboxes", "random": "A random note", "orphans": "Notes that link to nothing",
    "questions": "Questions in your notes", "onthisday": "On this day",
}  # fmt: skip


def _head(name: str, arg: str) -> str:
    return f"**{_HEADS.get(name, name.capitalize())}** (/{name} {arg}".rstrip() + ")"


def answer(session: Session, text: str, now: datetime) -> tuple[str, list[str]] | None:
    """The answer for an ordinary sentence that is several commands, or one command with
    other readings; and the lines to tap. None for anything else (`slash.answer` takes it)."""
    reads = chain(text)
    if reads:
        said = ", then ".join(f"/{name} {arg}".rstrip() for name, arg in reads)
        parts = [f"{_COUNTS[len(reads)]} answers, in the order asked: {said}."]
        parts += [f"{_head(name, arg)}\n\n{slash.COMMANDS[name].run(session, arg, now)}" for name, arg in reads]
        return "\n\n".join(parts), []
    other = others(text)
    picked = slash.infer(text)
    if not other or picked is None or picked[0] in _UNCHAINED:
        return None
    named = " or ".join(other)
    body = slash.answer(session, text, now)
    if body is None:
        return None
    return f"Read as /{picked[0]} {picked[1]}".rstrip() + f". It could also mean {named}.\n\n{body}", other
