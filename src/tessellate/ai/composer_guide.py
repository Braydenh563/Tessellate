"""A how-do-I question about the app, answered in Chat and Ask from the
Guide's own topics (L-chat-387): "where are my archived notes", "what keyboard
shortcut opens the command palette", "how do flashcards work".

Only when the question is framed as one about the app, a Guide topic matches,
and its subject is not what the notes are about (a word the notes do not
hold): "how do I make sourdough" with a sourdough note stays the notes'. The
answer is the topic's sentences that say the most about the question's own
words, then where the rest is read in the Guide.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.sentence_end import SENTENCE_END

_FRAMED = re.compile(
    r"^(?:how (?:do|does|can|should|would) (?:i|you|we|one|the|a|an|my|\w+s)\b|how to\b|where (?:are|is|do|can|does) |"
    r"what(?:'s| is| are)? (?:the )?(?:keyboard )?(?:shortcut|hotkey)s?\b|what (?:keyboard )?keys? (?:do|does|opens?|for|to|is|are)\b|"
    r"which (?:keyboard )?(?:shortcut|key|hotkey)s?\b|"
    r"what does the \w+(?: \w+)? do\b|is there an? (?:keyboard )?(?:way|shortcut|setting|hotkey) (?:to|for)\b|is it possible to\b|can i\b)",
    re.I,
)
#: The frame's words; never a subject.
_FRAME = frozenset(
    "how do does can should would i you we one the a an my to where are is what which there way can it its in on of for "
    "work works working use using used make get find see say says said keyboard shortcut shortcuts key keys hotkey possible "
    "note notes do this that app tessellate from with and but than into about at by as be was were will your our "
    "their them they me us so if then just also".split()
)
#: "how do my two voice memo ideas differ": comparing the person's own things is a notes compare, never the
#: Guide's topic on a word it shares ("voice", L-chat-562).
_NOTES_COMPARE = re.compile(r"\b(?:my|our)\b.*\b(?:differ|differs|different|difference|compare|versus|vs)\b", re.I)
_PLACE = re.compile(r"\b(?:Library|menu|filter|tab|Settings|sidebar|panel|bar|button|section|list)\b")
_KEYS = re.compile(r"\b(?:Ctrl|Cmd|Alt|Shift)\b")
_SENTENCE = re.compile(SENTENCE_END + r"\s+(?=[A-Z“\"])")
_SHOWN = 2
_LONG = 320
_SHORT = 90


def _stems(text: str) -> set[str]:
    """Each word's first five letters, a last "s" off first: "Ctrl+Enter saves" says how to save."""
    words = (w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2)
    return {(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)[:5] for w in words}


def _content(question: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", question.lower()) if w not in _FRAME and len(w) > 2]


def _not_in_notes(session: Session, words: list[str]) -> list[str]:
    """The content words no note holds: the app's words. None of them means the question is about the notes."""
    from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape

    return [word for word in words if session.scalar(
        select(Entry.id).where(Entry.is_deleted == False, Entry.content.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE)).limit(1)  # noqa: E712
    ) is None]


def _keys_said(sentence: str) -> str:
    """"Ctrl/Cmd+K" said as "Ctrl+K (Cmd+K on a Mac)"."""
    return re.sub(r"Ctrl/Cmd\+([\w+]+)", r"Ctrl+\1 (Cmd+\1 on a Mac)", sentence)


def _scored(question: str, words: list[str], topics: list[dict]) -> tuple[list[tuple[float, int, int, str, dict]], dict]:
    """(score, topic rank, sentence index, sentence, topic) for each sentence that names a word asked, and
    each topic's sentences by rank."""
    asked = _stems(" ".join(words))
    wants_keys = bool(re.search(r"\b(?:shortcut|key|keys|hotkey|keyboard)\b", question, re.I))
    wants_place = bool(re.match(r"^where\b", question, re.I))
    lowered = question.lower()
    scored: list[tuple[float, int, int, str, dict]] = []
    bodies = {}
    for rank, topic in enumerate(topics):
        phrases = [k for k in topic.get("keywords", ()) if " " in k and k in lowered]
        bodies[rank] = _SENTENCE.split(topic.get("body") or "")
        for index, sentence in enumerate(bodies[rank]):
            score = float(len(asked & _stems(sentence)))
            if not score:
                continue
            score += 0.5 * sum(1 for k in phrases if k in sentence.lower())
            score += 1.0 if wants_keys and _KEYS.search(sentence) else 0.0
            score += 1.0 if wants_place and _PLACE.search(sentence) else 0.0
            scored.append((score, rank, index, sentence, topic))
    return scored, bodies


_HOWTO = re.compile(r"^how (?:do|can|should|would) (?:i|you|we|one)\b", re.I)


def _howto_reads_it(question: str, words: list[str], topics: list[dict]) -> bool:
    """A "how do I ..." the composer's own how-to reader answers (`composer_help.help_line`, its handoffs: "#/settings/data",
    "[[", Appearance) keeps it: its step line names a word asked. This reader takes the questions it leaves to the notes."""
    if not _HOWTO.match(question):
        return False
    from tessellate.ai import composer_help

    best = composer_help.help_line(question, topics)
    return bool(best) and bool(_stems(" ".join(words)) & _stems(best[0]))


def answer(session: Session, typed: str) -> str | None:
    """The Guide's best sentences for a how-do-I question about the app, or None."""
    from tessellate.ai import help_chat

    question = " ".join(str(typed or "").replace("?", " ").split())
    if len(question) > 140 or not _FRAMED.match(question) or _NOTES_COMPARE.search(question):
        return None
    #: "Can I see more statistics" asks for the figures, not how to read them (the owner, 2026-12-13).
    from tessellate.ai.recognise_questions import stats_is_subject

    if stats_is_subject(question.lower()):
        return None
    #: A time named ("how should I spread my tasks this week") is the person's days, never the app's (z57).
    from tessellate.ai import when

    if when.find(question):
        return None
    #: Only the words the notes do not hold pick the Guide's sentences: "how does my biology note differ from
    #: my study plan" matched the study topic on "study", a word of the notes (e16, z57).
    words = _not_in_notes(session, _content(question))
    if not words:
        return None
    topics = help_chat.topics_for(question)[:3]
    if not topics or _howto_reads_it(question, words, topics):
        return None
    scored, bodies = _scored(question, words, topics)
    if not scored:
        return None
    picked = _picked(scored, bodies)
    said = " ".join(_keys_said(row[3]) for row in picked)
    return f"{said}\n\nThe Guide's {help_chat.topic_title(picked[0][4])} topic has the rest."


def _picked(scored: list[tuple[float, int, int, str, dict]], bodies: dict) -> list[tuple[float, int, int, str, dict]]:
    """The sentences said, in the body's own order: the best, and a second of the same topic that also names the
    subject; a short lead ("two places make a diagram") is said with the sentence after it, which names them."""
    #: A long list of everything (the shortcuts topic's "Everywhere: ...") loses a tie to a sentence about the one thing.
    scored.sort(key=lambda row: (-row[0], len(row[3]) > _LONG, row[1], row[2]))
    best = scored[0]
    picked = [row for row in scored if row[4] is best[4] and row[0] >= max(1.0, best[0] - 1) and len(row[3]) <= _LONG][:_SHOWN] or [best]
    if best not in picked:
        picked = [best]
    if len(best[3]) < _SHORT and best[2] + 1 < len(bodies[best[1]]):
        picked = [best, (0.0, best[1], best[2] + 1, bodies[best[1]][best[2] + 1], best[4])]
    return sorted(picked, key=lambda row: row[2])
