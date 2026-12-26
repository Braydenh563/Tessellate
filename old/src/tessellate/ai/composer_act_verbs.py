"""The act verb a command opens with ("please rename ..."): a leaf, so `composer_long` reads it without
importing `composer_intent` (which imports the composer's answer modules: an import cycle).
"""

from __future__ import annotations

#: The words that start an act on a note, and the act (`act_registry`).
_ACT_VERBS = {
    "rename": "rename", "retitle": "rename", "tag": "tag", "label": "tag", "untag": "untag", "pin": "pin", "unpin": "unpin",
    "star": "pin", "unstar": "unpin", "delete": "delete", "remove": "delete", "bin": "delete", "trash": "delete",
    "erase": "delete", "discard": "delete", "link": "link", "unlink": "unlink", "connect": "link", "add": "append",
    "append": "append", "move": "move", "file": "move",
}


_ACT_LEADS = ("please ", "pls ", "can you ", "could you ", "would you ", "will you ", "i want to ", "i'd like to ", "i would like to ", "just ", "ok ", "okay ", "hey ")


def _lead_act_verb(question: str) -> str | None:
    """The act verb a command opens with ("please rename ..."), or None for a
    question or any other sentence."""
    text = " ".join((question or "").lower().split()).strip(" .!?")
    changed = True
    while changed:
        changed = False
        for lead in _ACT_LEADS:
            if text.startswith(lead):
                text, changed = text[len(lead):], True
    first, _, rest = text.partition(" ")
    if first not in _ACT_VERBS or not rest or len(text.split()) > 14:
        return None
    #: "add up the budget" is a sum, not a line to add to a note.
    return None if first == "add" and rest.split()[0] in ("up", "together") else first
