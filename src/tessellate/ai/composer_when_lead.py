"""The sentence that answers a "when" ask is the one that says its words ("when does my lease end"
is "The lease ends on 30 June", never the habit line of the same note: L-chat-980)."""

from __future__ import annotations

import re

from tessellate.ai import composer_digest_cues

_STOP = frozenset("when what does did the my our is are was will and for that this with from have has how".split())
_DAY = re.compile(r"\d|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(?:today|tomorrow|tonight)\b", re.I)


def _stems(text: str) -> set[str]:
    return {w[:4] for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


def _score(question: str, sentence: str) -> int:
    return len(_stems(question) & _stems(sentence)) if _DAY.search(sentence) else 0


def better(lead, rest: list, question: str):  # noqa: ANN001, ANN201
    """The fact of the lead's note whose sentence shares more of the ask's words and names a day, else `lead`."""
    #: "when do I play golf" is answered by the habit's time the lead already says, not by the day the note says it began (L-chat-752).
    if composer_digest_cues.HABIT_WHEN.match(question.strip()) and composer_digest_cues.WhenCue(habit=True).score(lead.sentence.text) == 3:
        return lead
    same = [f for f in rest if f.view.id == lead.view.id]
    best = max(same, key=lambda f: _score(question, f.sentence.text), default=lead)
    return best if _score(question, best.sentence.text) > _score(question, lead.sentence.text) else lead
