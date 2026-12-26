"""Whether a question is for the notes attached to it, or for the notebook as well.

An attached note was only ever added to a search of everything: "what is the hydration" with the method
attached answered another bake's 80%, under a trail that said only the attached note was read (audit 1222 A1).
"""

from __future__ import annotations

import re

from tessellate.ai import note_rank, question_cues

points = note_rank.points


def only(question: str, terms: list[str], texts: list[str]) -> bool:
    """True when the attached notes are where the answer is read: the question points at them, names nothing, or
    names something they hold. `terms` are its subject's words. A question past them, or about a thing none of them names, searches too."""
    text = " ".join((question or "").split())
    if note_rank.WIDER.search(text):
        return False
    terms = note_rank.asked_about(text)
    if not terms or note_rank.IT.search(text):
        return True
    held = question_cues.stems(" ".join(texts)) | {word.lower() for word in re.findall(r"\w+", " ".join(texts))}
    named = [term for term in terms if term.lower() in held or question_cues.stems(term) & held]
    return 2 * len(named) >= len(terms)
