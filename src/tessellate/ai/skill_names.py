"""A skill called by its own name (the 2026-12-22 audit, a1): the Skills menu lists "Auto-tag my
notes" as working with no model, and typing those words searched the notes for "auto" and "tag".

Only the names the composer runs itself (`skill_composer.RUNS`), and the plain ways to say them. A
name that is an answer already ("daily review", "summarise my week", "link related notes") is left
to its reader, which answers in place."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:please|pls|now|ok|okay|can you|could you|would you|let's|run|do|give me|start)\s+)*(?:a |the )?"
_TAIL = r"(?:\s+(?:please|for me|now))*\W*$"
_MY = r"(?:(?:all )?(?:my|the|these) )?"

_NAMED = tuple((lazy_compile(_LEAD + f"(?:{body})" + _TAIL, re.I), name) for body, name in (
    (rf"(?:auto[- ]?tag|automatically tag) {_MY}(?:untagged )?notes(?: automatically)?|tag {_MY}notes (?:automatically|for me)|suggest (?:some )?tags for {_MY}notes", "Auto-tag my notes"),
    (r"find (?:my |the |any )?loose ends", "Find loose ends"),
    (r"pin the chats i (?:return to|come back to|use most)", "Pin the chats I return to"),
    (rf"archive {_MY}(?:stale|old|untouched) notes", "Archive stale notes"),
    (rf"(?:fix|check|repair) {_MY}links(?: between {_MY}notes)?", "Fix my links"),
    (rf"(?:tidy(?:ing)?(?:[- ]up)? suggestions|suggest what to tidy|what (?:should i|can i|needs) tidy(?:ing)?(?: up)?|(?:tidy|clean)(?: up)? {_MY}(?:notes|notebook))", "Tidy suggestions"),
    (rf"(?:notebook health(?: check)?|check the health of {_MY}notebook|health check(?: (?:on|of|for) {_MY}(?:notes|notebook))?)", "Notebook health check"),
    (r"find (?:me )?(?:the |any |some )?(?:notes (?:worth|to) (?:combining|merging|combine|merge)|(?:duplicate|similar) notes to (?:merge|combine))", "Find notes worth combining"),
))


def read(text: str) -> str | None:
    """The shipped skill `text` names, or None."""
    said = " ".join(text.replace("’", "'").split())
    return next((name for pattern, name in _NAMED if pattern.match(said)), None)
