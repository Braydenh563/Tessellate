"""\"change my handicap to 22\": a fact in a note, which no act can find by its name (L-chat-732)."""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai import act_registry

_FACT_CHANGE = re.compile(r"^(?:please\s+)?(?:change|set|update)\s+my\s+(?P<what>[a-z][a-z' -]{1,40}?)\s+to\s+(?P<new>[^?]{1,40})$", re.I)


def line(question: str, now: datetime) -> str | None:
    """An honest line telling how to say the swap, or None when an act reads the sentence or it is no such change."""
    fact = _FACT_CHANGE.match(" ".join(question.split()))
    if not fact or act_registry.READER is None or act_registry.READER(question, now) is not None:
        return None
    edit = act_registry.ACTS.get("edit_text")
    return f"I cannot change “{fact['what'].strip()}” by its name. Say the words to swap and the note instead" + (f", like this: {edit.example}." if edit else ".")
