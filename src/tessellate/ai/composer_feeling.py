""""How am I feeling", "how have I been feeling lately": the newest sentences the notes say a feeling in (L-chat-993).

The search read "feeling" as a word, and no note says it: they say "Felt tired", "Rough day at work",
"Helps with sleep". The sentences that name a feeling are read newest first, each with its note and day;
never a verdict on the person, only what they wrote.
"""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai.composer_study import Ctx, Reply, _link
from tessellate.core.calendar_words import localised_days
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_GAP

_ASKS = lazy_compile(
    r"^(?:so\s+|and\s+)?how\s+(?:am\s+i|have\s+i\s+been|was\s+i|did\s+i\s+feel|do\s+i\s+feel)(?:\s+(?:feeling|doing))?"
    r"(?:\s+(?:lately|recently|these\s+days|this\s+week|today))?\W*$", re.I)
#: A sentence that says how the writer felt: the verb, or a word that is one.
_FELT = lazy_compile(
    r"\b(?:felt|feel(?:ing)?|tired|exhausted|stressed|anxious|worried|happy|sad|low|rough|great|good\s+(?:day|week)|"
    r"bad\s+(?:day|week)|annoyed|upset|calm|excited|lonely|overwhelmed|burnt?\s+out)\b", re.I)
MAX_LINES = 3


def asks(question: str) -> bool:
    return bool(_ASKS.match(" ".join((question or "").split())))


def _line(said: str, note: dict) -> str:
    made = note.get("created_at")
    when = localised_days(f", {made.strftime('%A')} {made.day} {made.strftime('%B')}") if isinstance(made, datetime) else ""
    return f"- {said}{when}, from {_link(note)}."


def _felt(notes: list[dict]) -> list[tuple[str, dict]]:
    """(sentence, note) for each sentence that says a feeling, newest note first, one per note."""
    out = []
    for note in sorted(notes, key=lambda n: n.get("created_at") or datetime.min, reverse=True):
        lines = [s.strip(" -*#") for s in SENTENCE_GAP.split(str(note.get("content") or "")) if s.strip()]
        said = next((s for s in lines if _FELT.search(s)), None)
        if said and not note.get("archived"):
            out.append((said.rstrip("."), note))
        if len(out) == MAX_LINES:
            break
    return out


def answer(ctx: Ctx) -> Reply | None:
    if not asks(ctx.question or ""):
        return None
    found = _felt(ctx.notes)
    if not found:
        return Reply("None of your notes says how you felt. Write a line about your day and I can read it back.")
    lines = ["What your notes say about how you felt, newest first:"]
    lines += [_line(said, note) for said, note in found]
    return Reply("\n".join(lines), cites=[{"note_id": note.get("id"), "sentence": said} for said, note in found])
