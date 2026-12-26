"""The sentence that answers a "when" or a "how much" ask is the one that says its words ("when does my lease end"
is "The lease ends on 30 June", never the habit line of the same note: L-chat-980)."""

from __future__ import annotations

import re

from tessellate.ai import composer_digest_cues
from tessellate.ai.composer_digest_sentences import _spans

_STOP = frozenset("when what does did the my our is are was will and for that this with from have has how".split())


def _stems(text: str) -> set[str]:
    return {w[:4] for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


def _when_said(question: str, text: str) -> int:
    """How well a sentence says when: a habit's time asked for, a day, a window, then a clock time on its own."""
    cue = composer_digest_cues.WhenCue(habit=bool(composer_digest_cues.HABIT_WHEN.match(question.strip())))
    return 2 * cue.score(text) or int(any(s.kind == "time" for s in _spans(text, None)))


def _figure_said(question: str, text: str) -> int:
    return int(bool(re.search(r"\d", text)))


def _better(lead, rest: list, question: str, told):  # noqa: ANN001, ANN202
    """The fact of the lead's note whose sentence shares more of the ask's words and answers it at least as well, else
    `lead`: "Start is at 9am" says "start", but "Race is on 14 March" is when the marathon starts (R3-1), and the
    habit's time still answers "when do I play golf" (L-chat-752)."""
    asked, had = _stems(question), told(question, lead.sentence.text)
    best, shared = lead, len(asked & _stems(lead.sentence.text)) if had else 0
    for fact in rest:
        same = len(asked & _stems(fact.sentence.text)) if fact.view.id == lead.view.id else 0
        if same > shared and told(question, fact.sentence.text) >= max(had, 1):
            best, shared = fact, same
    return best


def when(lead, rest: list, question: str) -> tuple:  # noqa: ANN001
    """The lead of a "when" ask, and the facts left to say: the one that now leads is not said again under Also."""
    best = _better(lead, rest, question, _when_said)
    return best, [f for f in rest if f is not best]


def count(lead, facts: list, question: str):  # noqa: ANN001, ANN201
    return _better(lead, facts, question, _figure_said)
