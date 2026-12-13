"""A diagram ask is the Diagrams store's (L-chat-339): "what diagrams do I
have", "show me the diagram" list the .mmd documents, never a note sentence
that happens to say "diagram". Making one ("draw a flowchart of ...") stays
`composer_mermaid`'s; "open the diagram" stays the open act's."""

from __future__ import annotations

import re

from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_LEAD = r"(?:(?:please|pls|can you|could you|hey|ok|okay|so|and)[, ]+)*"
_ASKS = lazy_compile(
    rf"^{_LEAD}(?:(?:show|list|give|find)(?: me)? (?:all |every )?(?:of )?(?:my|the) diagrams?"
    r"|(?:what|which) diagrams? (?:do|did|have) i (?:have|got|made?|saved?|draw|drawn)"
    r"|(?:what|which) diagrams? (?:are there|exist|have i got)|do i have (?:any )?diagrams|(?:all )?my diagrams|diagrams)\W*$", re.I)
LISTED_MAX = 8


def asks(question: str) -> bool:
    return bool(_ASKS.match(" ".join((question or "").split())))


def answer(ctx: Ctx) -> Reply | None:
    said = ctx.asked or ctx.question
    if not asks(said) or not callable(ctx.documents_of):
        return None
    found = ctx.documents_of("mmd")
    if not found:
        return Reply("You have no diagrams yet. Start one from Documents, New diagram, or ask me to draw one from a note.")
    links = [f"[{d['title'] or 'Untitled'}](#/docs/{int(d['id'])})" for d in found[:LISTED_MAX]]
    if len(found) == 1:
        return Reply(f"Your one diagram: {links[0]}.")
    more = f"\n\nAnd {len(found) - LISTED_MAX} more in Documents." if len(found) > LISTED_MAX else ""
    return Reply(f"You have {len(found)} diagrams, newest edit first:\n\n" + "\n".join(f"- {link}" for link in links) + more)
