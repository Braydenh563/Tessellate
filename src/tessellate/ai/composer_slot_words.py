"""How a value question's words are split and said back (`composer_slots`)."""

from __future__ import annotations

import re

#: The words whose "'s" is "is"; after any other word it is a possessive.
_IS_SHORT = re.compile(r"\b(what|when|where|who|how|why|long|it|that|there|here)'s ")
#: Said before the thing, never part of its name ("for bake lasagne").
_LEAD = re.compile(r"^(?:(?:about|cook|bake|make|roast|heat|set|keep|leave)(?:\s+|$))+")
#: The question's own closing verb: "a date for the car tax", not "for the car tax due".
_TAIL = re.compile(r"\s+(?:(?:run|runs) out|due|expires?|starts?|ends?|happens?|arrives?)$")
_OWNER = re.compile(r"\b[\w-]+'s\b")


def tokens(q: str) -> list[str]:
    """`q` in lower case, "what's" opened to "what is" and "Jo's" left as Jo's."""
    return _IS_SHORT.sub(r"\1 is ", q.lower().replace("’", "'")).split()


def owned(flat: str) -> str:
    """What is asked about, where the question says whose ("jo's passport": "passport"); "" where it names no owner."""
    _, owner, rest = flat.replace("’", "'").rpartition("'s ")
    return _TAIL.sub("", rest).strip() if owner else ""


def thing(flat: str, note: str) -> str:
    """The thing asked about, as a line says it: without the verbs around it,
    and an owner's name with the capital the note gives it."""
    said = _TAIL.sub("", _LEAD.sub("", flat))
    note = note.replace("’", "'")

    def cased(m: re.Match) -> str:
        found = re.search(rf"\b{re.escape(m[0])}", note, re.I)
        return found[0] if found and found[0].lower() not in ("it's", "that's") else m[0]

    return _OWNER.sub(cased, said)
