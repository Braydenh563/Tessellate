"""The sentence that answers, led with, where the notes' own words and the question's shape settle it (L-chat-1906).

"What did Karen ask me to do" led with "Ask Karen for leave", "who is Milo" with a vet date, "where is my
internship" with the app's web search, and "what is the gym door code" with the bike's. Each shape here is
read once and answered from the one sentence that fills it: a doing ("X wants", "X covers"), who a name is,
a provider ("which airline"), a place for "my X", the to-do before an event, the quicker of two timings, and
the plain "not in your notes" for a code, a pay or a course date no note holds. Anything else is None.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, realise, recognise, study

_END = r"[?.!\s]*$"
_DID = re.compile(rf"^what (?:does|do|did) (?!i\b)(?:(?:the|my) )?(?P<who>[a-z][a-z' ]*?) (?P<verb>want|ask|cover|need|say|like|recommend)(?:s|ed)?(?: (?:me|us))?(?: (?:to do|for [a-z' ]+))?{_END}", re.I)
_WHO = re.compile(rf"^who is (?!my\b|the\b)(?P<name>[a-z]+(?: [a-z]+)?){_END}", re.I)
_PROVIDER = re.compile(rf"^which (?:airline|insurer|carrier|provider|telco) (?:am|do|did|is) .*?\b(?P<verb>[a-z]+?)(?:ing)?{_END}", re.I)
_WHERE = re.compile(rf"^where (?:(?:does|do) my (?P<who>[a-z]+) (?P<verb>meet|train|practise|rehearse)|is my (?P<thing>[a-z]+)){_END}", re.I)
_BEFORE = re.compile(rf"^what (?:should|do) i (?:need to )?do before (?:the |my )?(?P<event>[a-z]+){_END}", re.I)
_WHICH_IN = re.compile(rf"^which (?P<noun>[a-z]+) is in (?P<month>january|february|march|april|may|june|july|august|september|october|november|december){_END}", re.I)
_QUICKER = re.compile(rf"^which (?:was|is) my (?P<dir>faster|fastest|quicker|quickest|slower|slowest) (?P<noun>[a-z]+){_END}", re.I)
_TIMED = re.compile(r"\b(?P<far>\d+(?:\.\d+)?) ?(?P<unit>km|k|mi|miles?|m|laps?|lengths?) in (?P<t>\d+)(?::(?P<s>\d\d))? ?(?:minutes?|mins?)?\b", re.I)
#: The unit's size in its own kind, so "5k in 25" and "10 km in 48" are compared by pace, not by the clock.
_UNIT = {"km": ("m", 1000.0), "k": ("m", 1000.0), "m": ("m", 1.0), "mi": ("m", 1609.34), "mile": ("m", 1609.34), "miles": ("m", 1609.34),
         "lap": ("lap", 1.0), "laps": ("lap", 1.0), "length": ("length", 1.0), "lengths": ("length", 1.0)}
_CODE = re.compile(rf"^what(?: is|'s) (?:the |my )(?P<what>(?:(?!(?:on|of|in|about|for|with) )[a-z0-9']+ ){{1,3}}(?:code|password|pin)){_END}", re.I)
_PAY = re.compile(rf"^how much does (?!it\b|my\b)(?P<name>[a-z]+) (?:earn|make|get paid){_END}", re.I)
_COURSE = re.compile(rf"^when(?: is|'s) (?:the |my )?(?P<what>(?P<course>[a-z]{{3,4}}\d{{3,4}}) (?:final|mid sem|exam|quiz|tutorial|lecture)){_END}", re.I)
_PAID = re.compile(r"\b(?:earns?|paid|pay|salary|wage|rate)\b", re.I)
_SHAPES = (_DID, _WHO, _PROVIDER, _WHERE, _BEFORE, _WHICH_IN, _QUICKER, _CODE, _PAY, _COURSE)


def _led(sentence: str, note_id: int, content: str, subject: str) -> tuple[str, int, str]:
    said = realise.shift_person(sentence).rstrip(".")
    return f"{said[:1].upper()}{said[1:]}, {ask_focus._cited(note_id, content)}.", note_id, subject


def _has(text: str, word: str) -> bool:
    return bool(re.search(rf"\b{re.escape(word)}(?:'s|s)?\b", text, re.I))


def _rows(notes: list) -> list[tuple[int, str, str]]:
    return [(note_id, content, s) for note_id, content, _title_stems, sentences in notes for s in sentences]


def _did(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    who, verb = m["who"].lower(), m["verb"].lower()
    forms = rf"(?:{verb}(?:s|ed)?)\b"
    about = [n for n in notes if all(_has(n[1], w) for w in who.split())]
    #: The subject's own doing first ("Karen asked me"), then a pronoun's in a note about them.
    for lead in (rf"^{re.escape(who)} {forms}", rf"^(?:she|he|it|they) {forms}"):
        for note_id, content, sentence in _rows(about):
            if re.search(lead, sentence, re.I):
                return _led(sentence, note_id, content, who)
    return None


def _who(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    name = m["name"]
    for note_id, content, _title_stems, sentences in notes:
        #: A note that opens on who they are is already led by its opening.
        for sentence in sentences[1:]:
            if re.match(rf"{re.escape(name)} is (?:my|our|a|an|the)\b", sentence, re.I):
                return _led(sentence, note_id, content, name.lower())
    return None


def _provider(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    verb = m["verb"].lower().removesuffix("y")
    for note_id, content, _title_stems, sentences in notes:
        if not re.search(rf"\b{verb}", content, re.I):
            continue
        #: "Flights cost 1,280 return with Qantas": the seller of a priced thing, not a companion.
        for sentence in sentences:
            if re.search(r"\bcosts?\b|\bfares?\b|\bpaid\b|[£$€]\d", sentence, re.I) and (found := re.search(r"\b(?:with|on) (?P<name>[A-Z][\w&'-]+(?: [A-Z][\w&'-]+)?)", sentence)):
                text, note, _ = _led(sentence, note_id, content, verb)
                return f"{found['name']}: {text}", note, verb
    return None


def _where(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    subject, verb = (m["who"] or m["thing"]).lower(), (m["verb"] or "").lower()
    #: A thing is placed only by a note titled for it: "where is my umbrella" is not every note that says one.
    about = [n for n in notes if _has(study.note_title(n[1]), subject)]
    for note_id, content, sentence in _rows(about):
        if (not verb or re.search(rf"\b{verb}", sentence, re.I)) and (place := ask_focus._place(sentence, now)):
            text, note, _ = _led(sentence, note_id, content, subject)
            return f"{place[:1].upper()}{place[1:]}: {text}", note, subject
    return None


def _before(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    event = m["event"].lower()
    for note_id, content, sentence in _rows([n for n in notes if _has(study.note_title(n[1]), event)]):
        dated = any(s.kind in ("date", "time") for s in recognise.recognise(sentence, now=now))
        if not dated and not _has(sentence, event):
            return _led(sentence, note_id, content, event)
    return None


def _which_in(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    noun, month = m["noun"].lower(), m["month"].lower()
    held = [(i, c, s) for i, c, s in _rows(notes) if _has(s, noun) and re.search(rf"\b\d{{1,2}} {month}\b", s, re.I)]
    return _led(held[0][2], held[0][0], held[0][1], noun) if len(held) == 1 else None


def _quicker(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    noun = m["noun"].lower()
    timed = []
    for note_id, content, sentence in _rows(notes):
        found = _TIMED.search(sentence)
        if found and (_has(study.note_title(content).lower(), noun) or _has(sentence, noun) or study.note_title(content).lower().startswith(noun[:3])):
            kind, size = _UNIT[found["unit"].lower()]
            if far := float(found["far"]) * size:
                timed.append(((int(found["t"]) * 60 + int(found["s"] or 0)) / far, sentence, note_id, content, kind))
    if len(timed) < 2 or len({row[4] for row in timed}) > 1:
        return None
    pick = max if m["dir"].lower().startswith("slow") else min
    _, sentence, note_id, content, _ = pick(timed, key=lambda row: row[0])
    return _led(sentence, note_id, content, noun)


def _unsaid(what: str) -> tuple[str, None, str]:
    return f"Nothing in your notes says {what}.", None, what


def _code(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    asked = m["what"].lower().split()
    if any(all(_has(content, w) for w in asked) for _, content, _t, _s in notes):
        return None
    return _unsaid(f"the {m['what'].lower()}")


def _pay(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    name = m["name"]
    if any(_has(content, name) and _PAID.search(content) for _, content, _t, _s in notes):
        return None
    return _unsaid(f"what {name.capitalize()} earns") if any(_has(c, name) for _, c, _t, _s in notes) else None


def _course(m: re.Match, notes: list, now: datetime):  # noqa: ANN202
    words = m["what"].lower().split()
    if any(all(_has(content, w) for w in words) for _, content, _t, _s in notes):
        return None
    return _unsaid(f"when the {m['course'].upper()} {' '.join(words[1:])} is")


_READERS = dict(zip(_SHAPES, (_did, _who, _provider, _where, _before, _which_in, _quicker, _code, _pay, _course)))


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int | None, str] | None:
    """(the answer, the note it quotes or None when no note says it, what was asked about), else None."""
    asked = " ".join((question or "").split())
    for shape, reader in _READERS.items():
        if m := shape.match(asked):
            return reader(m, ask_claim.notes(session, words), now)
    return None
