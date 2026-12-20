"""A question no note answers says so in one line, and quotes nothing (L-chat-980).

"When is Tom's birthday" was answered with Mum's, "who is my landlord's plumber" with the property manager,
and "what is the gym door code" with the gym's price: the nearest note was quoted for a thing it does not
hold. Here the question is read once into the thing it asks about ("Tom's birthday", "the gym door code",
"Priya live"), and a thing is recorded only when one visible note holds every word of it (its title
counting, as for the other typed readers). When none does, the answer is that the notes do not say,
naming the words no note holds, or the ones never written together.

Only a plain question about a thing is read here: "when / where / who / what / how much is X", X a
thing named by nouns. One that names a doing ("who is bringing the salad", "where does Tom work"), a
figure or a sum ("what is 17 * 23", "what is 6 feet in cm"), a part of something ("the status of my list"),
no thing ("where is it"), the diary or the app is another reader's, and a thing a note or a reminder holds
is recorded. This reader runs after the typed readers and before the composer's.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus

_ASKS = re.compile(
    r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?P<ask>when|where|who|what|how much)\s+(?P<aux>is|are|was|were)\s+(?P<rest>.+?)[?.!\s]*$", re.I)
#: Another reader's question: a pronoun, the diary, the app, a sum or a choice, the writer's own doings.
_OTHERS = re.compile(
    r"\b(?:i|me|we|us|it|that|this|they|them|those|these|he|she|him|her|his|their|there|you|your|today|tomorrow|tonight|yesterday|week|month|year|"
    r"next|last|first|notes?|settings?|app|button|tab|page|chat|spend|spent|total|altogether|left|or|than|each|every|all|any|anything)\b", re.I)
#: A doing, a figure, a part of a thing or two things set side by side: never a thing named by nouns alone.
_DOING = re.compile(r"\b\d|[*+/^=%]|\b\w{2,}(?:ing|ed)\b|\b(?:of|between|in|into|to|from|with|for|by|and)\b", re.I)
#: Words that name what is asked for, or a note's shape, never the thing: "what is on my groceries list",
#: "what is dad's flight number" ("Flight QF128"); a kind of event is not the thing either: "when is my
#: dentist appointment" is answered by "Check-up booked for 21 November with Dr Patel".
_ASKED_FOR = frozenset({"list", "thing", "stuff", "name", "number", "code", "happen", "go", "get", "have", "need", "want", "do", "make",
                        "appointment", "appt", "booking", "book", "meeting", "meet", "event", "session", "plan", "visit", "trip", "deadline"}) | ask_focus.SLOT_NOUNS


def _thing(question: str, words: ask_claim.Words) -> tuple[str, tuple[str, ...]] | None:
    """(the thing as written, its stems) of a plain wh-question; None for any other sentence."""
    found = _ASKS.match(" ".join((question or "").split()))
    if not found or _OTHERS.search(found["rest"]) or _DOING.search(found["rest"]):
        return None
    rest = re.sub(r"^(?:my|our|the|a|an)\s+", "", found["rest"], flags=re.I)
    stems = tuple(dict.fromkeys(w for w in words(rest) if w not in _ASKED_FOR))
    return (rest, stems) if stems else None


def said(session: Session, question: str, words: ask_claim.Words) -> str | None:
    """The one line saying the notes do not record the thing asked about; None when a note holds it."""
    read = _thing(question, words)
    if read is None:
        return None
    rest, stems = read
    held: set[str] = set()
    notes = [*ask_claim.notes(session, words), *_reminders(session)]
    for _, _, title, sentences in notes:
        noted = {w for s in sentences for w in words(s)} | set(title)
        if all(ask_claim.same(w, noted) for w in stems):
            return None
        held |= {w for w in stems if ask_claim.same(w, noted)}
    text = " ".join(content for _, content, _, _ in notes)
    unheld = [w for w in stems if w not in held]
    if unheld:
        return f"Your notes don't say. None of them mentions {_written(rest, unheld, words, text, 'or')}."
    return f"Your notes don't say. No note has {_written(rest, list(stems), words, text, 'and')} together."


def _reminders(session: Session) -> list[tuple[int, str, tuple[str, ...], list[str]]]:
    """Each open reminder as a one-sentence note: "Dentist at 3" in a reminder records the dentist."""
    from sqlalchemy import select

    from tessellate.core.database import Reminder

    texts = session.scalars(select(Reminder.text).where(Reminder.deleted_at.is_(None))).all()
    return [(0, text or "", (), [text or ""]) for text in texts]


def _written(rest: str, stems: list[str], words: ask_claim.Words, text: str, joiner: str) -> str:
    """The question's own words for `stems` ("Tom", "birthday"), a name in the case the notes write it."""
    typed = [re.sub(r"[’']s$", "", w) for w in re.findall(r"[\w’'-]+", rest) if (words(w) or [""])[0] in stems]
    typed = [_cased(w, text) for w in dict.fromkeys(typed)] or stems
    return typed[0] if len(typed) == 1 else ", ".join(typed[:-1]) + f" {joiner} " + typed[-1]


def _cased(word: str, text: str) -> str:
    """"tom" as "Tom" when the notes only write it with a capital: a name, not a common word."""
    seen = sorted({m.group(0) for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.I)})
    return seen[0] if len(seen) == 1 and word.islower() and seen[0][:1].isupper() else word

