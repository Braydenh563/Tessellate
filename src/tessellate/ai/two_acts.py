"""One sentence that asks for two acts ("pin the dentist note and remind me to call them
tomorrow", "delete the dentist note and the boiler note"): the first is read, the second is
named back as not done yet, so neither is dropped without a word (L-chat-532)."""

from __future__ import annotations

import re

_VERB = r"(?:pin|unpin|star|unstar|favou?rite|unfavou?rite|delete|remove|archive|unarchive|rename|tag|open|move|remind me|add|make|create|write|find|search|show)"
_ACT_AND_ACT = re.compile(rf"^(?P<a>{_VERB}\b.+?)[,;]?\s+and\s+(?:then\s+)?(?P<b>{_VERB}\b.+)$", re.I)
_SAME_VERB = re.compile(r"^(?P<verb>pin|unpin|delete|remove|archive|unarchive|open)\s+(?P<a>(?:the|my)\s+.+?\bnotes?)\s+and\s+(?P<b>(?:the|my)\s+.+)$", re.I)


_POINTS_BACK = re.compile(r"^(?:pin|unpin|star|unstar|favou?rite|unfavou?rite|delete|remove|archive|unarchive|open)\s+(?:it|that|this|them)$", re.I)


def points_back(second: str) -> bool:
    """A second act on whatever the first one named ("pin it")."""
    return bool(_POINTS_BACK.match(second))


def split(text: str) -> tuple[str, str] | None:
    """(first act, second act) as two sentences, or None for a sentence with one act."""
    said = " ".join(str(text or "").strip().rstrip(".!?").split())
    same = _SAME_VERB.match(said)
    if same:
        return f"{same['verb']} {same['a']}", f"{same['verb']} {same['b']}"
    found = _ACT_AND_ACT.match(said)
    return (found["a"], found["b"]) if found else None


def not_done_line(second: str) -> str:
    return f"That was two things. I took the first. Not done yet: “{second}”."


def one_act(asked: str) -> bool:
    """Something was asked and it is one act: "tag it as urgent and pin it" is two, and the registry reads one, so
    its card would replace the model's call for the other."""
    return bool(asked) and not split(asked)
