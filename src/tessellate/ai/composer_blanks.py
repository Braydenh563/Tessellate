"""A draft's blanks filled from a note: the sum someone owes and what it was
for, and what the person a birthday poem is for likes. Nothing is filled that no
line says."""

from __future__ import annotations

import re

_TO = re.compile(r"^(?:Hi|Hey|Dear) (?P<name>[A-Z][a-z'-]{1,20}),", re.M)
_POEM_FOR = re.compile(r"\bbirthday poem\b.*?\bfor (?:my |our )?(?P<who>[a-z]+)\b|\bpoem\b.*?\bfor (?:my |our )?(?P<who2>[a-z]+)'s\b.*\bbirthday\b", re.I)
_LIKES = re.compile(r"\b(?:likes?|loves?|enjoys?|is into) (?P<loves>[^.!?;\n]+?)(?= and (?:hates|dislikes|can't|doesn't)\b| but\b|[.!?;\n]|$)", re.I)


def wanted(question: str, draft: str) -> str:
    """The person a note has to be found for, or ""."""
    if ("[amount]" in draft or "[what it was for]" in draft) and (found := _TO.search(draft)):
        return found["name"].lower()
    found = _POEM_FOR.search(question)
    return (found["who"] or found["who2"]).lower() if found and not _LIKES.search(question) else ""


def owed(draft: str, name: str, texts: list[str]) -> str:
    """"Joe owes me £45 for the gig tickets" in place of [amount] and [what it was for]."""
    said = re.compile(rf"\b{re.escape(name)} owes me (?P<sum>[£$€]\s?\d[\d,]*(?:\.\d\d)?|\d+ (?:pounds|dollars|euros))(?: for (?P<what>[^.!?;\n]+))?", re.I)
    found = next((m for text in texts for m in said.finditer(text)), None)
    if not found:
        return draft
    made = draft.replace("[amount]", found["sum"])
    return made.replace("[what it was for]", found["what"].strip()) if found["what"] else made


def likes(question: str, name: str, texts: list[str]) -> str:
    """The poem ask with what a note about them says they like, for the poem's own verse on it."""
    for text in texts:
        if re.search(rf"\b{re.escape(name)}\b", text, re.I) and (found := _LIKES.search(text)):
            kin = f"my {name}" if not re.search(rf"\b(?:my|our) {re.escape(name)}\b", question, re.I) else ""
            asked = re.sub(rf"\bfor {re.escape(name)}\b", f"for {kin}", question, flags=re.I) if kin else question
            return f"{asked.rstrip(' .?!')}, she likes {found['loves'].strip()}"
    return ""
