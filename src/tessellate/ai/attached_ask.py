"""Whether a question is for the notes attached to it, or for the notebook as well.

An attached note was only ever added to a search of everything: "what is the hydration" with the method
attached answered another bake's 80%, under a trail that said only the attached note was read (audit 1222 A1).
"""

from __future__ import annotations

import re

from tessellate.ai import note_rank, question_cues, realise
from tessellate.core.lazyre import lazy_compile

#: The person asks past what they attached.
_WIDER = lazy_compile(
    r"\b(?:other|else|elsewhere|anywhere|everywhere|across|related|similar|compared?|versus|vs|connect(?:s|ed|ion|ions)?|"
    r"(?:all|rest) (?:of )?(?:my|the)|my (?:whole |entire )?(?:notes|notebook)|every note)\b",
    re.I,
)
#: "What does it cost", "when is she coming": the thing or person meant is in the note in hand.
_IT = lazy_compile(r"\b(?:it|its|this|that|these|those|they|them|he|she|him|her|his|hers|their|here|attached)\b", re.I)


def points(question: str) -> bool:
    """"When is it due": the question is about the thing in hand, not the notebook's calendar or its counts."""
    text = " ".join((question or "").split())
    return bool(_IT.search(text)) and not _WIDER.search(text)


def only(question: str, terms: list[str], texts: list[str]) -> bool:
    """True when the attached notes are where the answer is read: the question points at them, names nothing, or
    names something they hold. `terms` are its subject's words. A question past them, or about a thing none of them names, searches too."""
    text = " ".join((question or "").split())
    if _WIDER.search(text):
        return False
    terms = note_rank.asked_about(text)
    if not terms or _IT.search(text):
        return True
    held = question_cues.stems(" ".join(texts)) | {word.lower() for word in re.findall(r"\w+", " ".join(texts))}
    named = [term for term in terms if term.lower() in held or question_cues.stems(term) & held]
    return 2 * len(named) >= len(terms)


def missed(question: str, result: dict, notes: list[dict], outside: bool, terms: list[str]) -> bool:
    """True when the attached notes are all there is, the question is for them, and the answer found nothing in them."""
    if not all(note.get("attached") for note in notes) or not (result.get("missed") or outside):
        return False
    return only(question, terms, [str(note.get("content") or "") for note in notes])


#: A note this short is read out whole: the fact asked may be in its second sentence.
_WHOLE_CHARS = 300


def words(result: dict, notes: list[dict], *, month_first: bool) -> dict:
    """`result` answering with the attached notes' own words, whole where short, each cited."""
    parts: list[tuple] = [("template", "From what you attached: ")]
    for note in notes:
        text = " ".join(str(note.get("content") or "").split())
        parts.append(("quote", text if len(text) <= _WHOLE_CHARS else text[:_WHOLE_CHARS].rsplit(" ", 1)[0] + " …", note["id"]))
        parts.append(("template", " "))
    parts.pop()
    return {**result, "parts": parts, "text": realise.parts_text(parts, month_first), "missed": False, "shape": "what"}
