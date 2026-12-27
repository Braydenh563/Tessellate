"""A statement of need before the question ("I need to figure out what to study, what exams are coming up?"):
the question after its comma is the ask (L-chat-1894). Plain words, one comma, anchored: linear."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_NEED_THEN_ASK = lazy_compile(
    r"^(?:i(?:'m| am)? (?:need|want|have|got|trying|'d like|would like)[^,?]{0,80}),\s*((?:what|which|who|when|where|how|do|does|is|are|can)\b[^,?]{0,80}\?)$", re.I)


def ask_after_need(text: str) -> str:
    """The question closing "I need to ..., what ...?", else `text`."""
    found = _NEED_THEN_ASK.match(text.strip())
    return found.group(1) if found else text


#: Someone, not a thing to call or reach: "how do I call a function in python" and "reach the summit" were looked up as a
#: phone number, so a question anyone could answer was refused for want of one.
_REACH = lazy_compile(
    r"^how (?:do|can|could|would) (?:i|we) (?:contact|reach(?! the\b)|call|ring|get (?:in touch with|hold of)|phone) "
    r"(?!(?:me|it|this|that|these|those|them|you|an?|some|any)\b)(?!.*\b(?:in|of|on|from|with|using|via|for|to|by|back)\b)([a-z][a-z' -]{1,30}?)\s*\??$",
    re.I,
)


def reach_as_number(text: str) -> str:
    """"how do I contact Sarah" asks for her number: said so, so the notes' phone line answers (L-chat-869)."""
    found = _REACH.match(text.strip())
    return f"what is {found.group(1)}'s phone number?" if found else text
