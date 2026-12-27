"""Whether a thing is finished, from a line that says it was: "is the export fix done" over "Shipped the export fix".

The line was found and quoted with no yes (L-general-3260), and "have I finished the export fix" was told no note says
so, because the finishing is said with another verb. A thing shipped is done; a thing done need not be shipped. A plan
("ship the oven back"), a part ("finished half of the report") and a denial confirm nothing, and a later line that gives
the state itself is `ask_claim`'s."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus
from tessellate.core.request_words import ASK_LEAD

_SOON = r"(?:(?:already|ever|finally|all|now|yet|been|got|get|actually)\s+)*"
_STATE = r"(?:done|finish(?:ed)?|completed?|ready|ship(?:ped)?|live|launch(?:ed)?|release(?:d)?|deploy(?:ed)?|deliver(?:ed)?|go(?:ne)? (?:live|out))"
_END = r"(?:\s+(?:yet|now|already|then))?[?.!\s]*$"
_ASKED = tuple(re.compile(ASK_LEAD + form + _END, re.I) for form in (
    rf"(?P<me>did|have) (?:i|we)\s+{_SOON}(?P<state>{_STATE})\s+(?:with\s+)?(?P<thing>.+?)",
    rf"(?:is|are|was|were|did|has|have)\s+(?P<thing>.+?)\s+{_SOON}(?P<state>{_STATE})",
))
_SHIPS = r"(?:shipped|launched|released|deployed|delivered|(?:went|gone|is|are|now) live|(?:went|gone) out)"
_FINISHES = rf"(?:{_SHIPS}|finished|completed|wrapped up|signed off|done with)"
#: Asked of the shipping, only a shipping answers.
_IS_SHIPPING = re.compile(r"^(?:ship|live|launch|release|deploy|deliver|go)", re.I)
_CUT = re.compile(r"[,;:.()]|\s(?:and|but|on|in|at|to|for|from|by|of|with|because|after|before|this|last)\b", re.I)
_WHO = r"(?:(?:i|we|they|he|she|have|has|just|finally|also|the team|[A-Z][\w'’]+)[, ]+){0,3}"


def _doings(sentence: str, verbs: str) -> list[tuple[str, str]]:
    """(the words before the verb, the thing done) of a line that says a finishing, either way round."""
    found = []
    if active := re.match(rf"\W*(?P<who>{_WHO})(?P<verb>{verbs})\s+(?P<thing>.+)", sentence, re.I):
        found.append((active["who"], _CUT.split(active["thing"], 1)[0]))
    if passive := re.match(rf"\W*(?P<thing>[^,;:]+?)\s+(?:(?:has|have|had|was|were|is|are|been|finally|just|now)\s+)*(?P<verb>{verbs})\b", sentence, re.I):
        found.append((passive["thing"], passive["thing"]))
    return found


def _says(sentence: str, verbs: str, thing: list[str], title: set[str], words: ask_claim.Words, now: datetime) -> bool:
    """The line finishes the whole of the thing asked: the last word of what it finishes is the thing's own."""
    #: Most lines name no finishing, or not of this, so the days are read out of the few that do: 0.6 ms a line.
    if not re.search(verbs, sentence, re.I) or not all(ask_claim.same(t, title.union(words(sentence))) for t in thing):
        return False
    for lead, done in _doings(ask_claim.untimed(sentence, now), verbs):
        stems = list(words(done))
        if (stems and any(ask_claim.same(t, {stems[-1]}) for t in thing) and all(ask_claim.same(t, set(stems) | title) for t in thing)
                and not ask_claim._NOT.search(f"{lead} {done}") and not ask_claim._PLANNED.search(f"{lead} {done}")):  # noqa: SLF001
            return True
    return False


def _written(session: Session) -> dict[int, datetime]:
    from tessellate.repo import visible_notes

    return {row.id: row.created_at for row in visible_notes.texts(session)}


def _newest(session: Session, verbs: str, thing: list[str], words: ask_claim.Words, now: datetime) -> tuple[datetime, int, str, str] | None:
    """(when written, note id, content, line) of the newest line that says the finishing: read from the newest back, so
    the days are taken out of the lines up to it and no further (0.6 ms each, 1.3 s over 5,000 notes)."""
    written = _written(session)
    held = sorted(ask_claim.notes(session, words, thing), key=lambda note: (written[note[0]], note[0]), reverse=True)
    lines = ((written[i], i, content, s) for i, content, title, sentences in held for s in sentences if _says(s, verbs, thing, set(title), words, now))
    return next(lines, None)


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:
    """(the yes and the line, the note it quotes, the thing) when a note says the thing asked about was finished."""
    asked = next((m for form in _ASKED if (m := form.match(" ".join((question or "").split())))), None)
    thing = list(words(asked["thing"])) if asked and not ask_claim._OTHERS.search(asked["thing"]) else []  # noqa: SLF001
    if not thing:
        return None
    found = _newest(session, _SHIPS if _IS_SHIPPING.match(asked["state"]) else _FINISHES, thing, words, now)
    #: "Did I finish it" over "Finished it" is the record reader's own.
    if not found or (asked.groupdict().get("me") and set(words(asked["state"])) & set(words(found[3]))):
        return None
    when, note_id, content, sentence = found
    other = ask_claim.said(session, question, now, words)
    if other and other[1] != note_id and _written(session)[other[1]] >= when:
        return other
    return f"Yes. {ask_focus.quoted(sentence)}, {ask_focus._cited(note_id, content)}.", note_id, " ".join(thing)  # noqa: SLF001

