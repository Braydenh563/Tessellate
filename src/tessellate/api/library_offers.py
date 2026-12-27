"""What the Library offers to add (an address in a note, somebody the notes name), the dates in your notes a reminder is
offered for, the changes a later note made, and their one "Not now".

A no is remembered whether or not Adapt to me is on, so it is a setting and not a correction: a list of marks, a hash
for an address or for what comes round again, a number for a person, a note's number and a day for a date, two notes' numbers for a change, never a note's words. Every route's
`not-now` is `keep_back`.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from tessellate.core import deps

PREFERENCE = "library_not_now"
#: The newest noes kept; an older one may be offered again.
MOST_KEPT = 2000


class NotNow(BaseModel):
    key: str = Field(max_length=60, pattern=r"^(?:link:[0-9a-f]{20}|person:\d{1,18}|date:\d{1,18}:\d{4}-\d\d-\d\d|moved:\d{1,18}:\d{1,18}|repeat:[0-9a-f]{20}|done:\d{1,18}-[0-9a-f]{16})$")
    undo: bool = False


def kept_back() -> list[str]:
    return [str(key) for key in (deps.get_config().get_preference(PREFERENCE, []) or [])]


def keep_back(body: NotNow) -> dict:
    keys = [key for key in kept_back() if key != body.key]
    if not body.undo:
        keys.append(body.key)
    deps.get_config().set_preference(PREFERENCE, keys[-MOST_KEPT:])
    return {"kept_back": not body.undo}
