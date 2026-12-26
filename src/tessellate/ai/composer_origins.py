"""Where a word comes from (L-chat-8402): "where does the word salary come from" was read as asking for the Improve writing topic."""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

_ASKED = re.compile(
    r"^(?:(?:so|and|hey|ok) )*(?:where (?:does|did) (?:the |that )?(?:word|name|term) (?P<a>[\w-]+) (?:come|originate|originally come) from|(?:what(?:'?s| is) )?(?:the )?(?:origins?|etymology) of (?:the )?(?:word |name |term )?(?P<b>[\w-]+)"
    r"|(?:why (?:is|are|do (?:we|they) call) )(?:it |they |them )?(?:called )?(?:an? )?(?P<c>[\w-]+)(?: called (?:that|an? \w+|\w+))?|how did (?P<d>[\w-]+) get its name)\b(?P<rest>.*)$", re.I)


@functools.lru_cache(maxsize=1)
def _words() -> dict[str, str]:
    return json.loads((Path(__file__).parent / "data" / "general_origins.json").read_text(encoding="utf-8"))["words"]


def origin(question: str) -> tuple[str, str] | None:
    """(what is said, the word) for a word whose history is asked; None when nothing is known of it, or it is not asked."""
    found = _ASKED.match(" ".join(question.replace("’", "'").split()).strip(" ?.!"))
    if not found:
        return None
    word = next(w for w in (found["a"], found["b"], found["c"], found["d"]) if w).lower().strip('"')
    told = _words().get(word) or _words().get(word.rstrip("s"))
    #: "why is a sandwich so filling" asks of the thing: only a naming ("why is it called") asks of the word.
    if not told and (found["a"] or found["b"] and "etymology" in question.lower()):
        return f"I don't hold the history of “{word}”. “Define {word}” gives you what it means, and with web search on I can look up the rest.", word
    if not told or found["c"] and "call" not in question.lower():
        return None
    return f"**{word[0].upper() + word[1:]}:** {told[0].upper() + told[1:]}.", word
