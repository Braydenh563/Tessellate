"""Who is on a thing: the people its notes name with a part in it ("Priya is the PM", "Owner: Sam Lee"), and the notes
titled for a person that say the thing ("Tom Becker": "Runs the Harbor backend").

"Who is on it?" after a project said the project "comes up once" (L-chat-3250). A labelled group ("Panel: Dana, Omar")
is `ask_field`'s, read first; this is for notes with no such label. A capital alone makes nobody a person: the name has
a role or an act beside it and is no ordinary word (`promises_read.is_person`)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, promises_read, realise, study
from tessellate.core.request_words import ASK_LEAD

_IS = r"(?:['’]s| is| are| was| were)"
_ASKED = re.compile(rf"{ASK_LEAD}who(?P<else> else)?{_IS}\s+(?:working\s+|involved\s+|helping\s+)?(?:on|with|in)\s+(?P<thing>.+?)[?.!\s]*$", re.I)
_INVOLVED = re.compile(rf"{ASK_LEAD}who(?P<else> else)?{_IS}\s+(?:involved|taking part)[?.!\s]*$", re.I)
_IT = re.compile(r"^(?:it|this|that|there|(?:the|this|that) (?:project|trip|team|job|event|plan))$", re.I)
#: Words of a title that say what kind of note it is, not what it is on: "Harbor budget check" is on Harbor.
_KIND = frozenset("project trip team budget check plan note list meeting log launch review the job event update status notes".split())
_NAME = r"[A-Z][\w'’-]+(?: [A-Z][\w'’-]+){0,2}"
_PART = r"(?:own|lead|run|manage|design|build|handle|write|review|test|develop|organi[sz]e|coordinate|chair|host)"
_LABEL = r"(?:owner|lead(?:er)?|manager|pm|sponsor|author|editor|designer|developer|engineer|coach|teacher|tutor|host|organi[sz]er|chair|contact|builder|architect|reviewer|producer|director|assignee|assigned to)"
_SAID = (
    re.compile(rf"(?P<name>{_NAME}) (?:is|are|was) (?:the|our|my|an?) \w"),
    re.compile(rf"(?P<name>{_NAME}) (?:(?:will|is going to|has to) {_PART}|{_PART}s|is {_PART}\w*ing)\b"),
    re.compile(rf"(?i:\b{_LABEL}):\s*(?P<name>{_NAME})"),
    re.compile(rf"(?P<name>{_NAME}) \([a-z][^()\n]{{1,39}}\)"),
)


class Part(NamedTuple):
    name: str
    sentence: str
    note_id: int
    content: str


def _person(name: str, thing: set[str], words: ask_claim.Words) -> bool:
    return not set(words(name)) & thing and promises_read.is_person(name, frozenset(), opens=True)


def _parts(note: tuple[int, str, set[str]], thing: set[str], words: ask_claim.Words) -> list[Part]:
    """The people one note gives a part in the thing: named in a note filed for it, or the person a note is titled for."""
    note_id, content, filed = note
    sentences = ask_focus._sentences(content)  # noqa: SLF001
    if all(ask_claim.same(t, filed) for t in thing):
        return [Part(m["name"], s, note_id, content) for s in sentences for said in _SAID for m in said.finditer(s) if _person(m["name"], thing, words)]
    title = study.note_title(content)
    if not content.lstrip().startswith("#") or not re.fullmatch(_NAME, title) or not _person(title, thing, words):
        return []
    #: "He wants a summary of Orion" is what they ask of it; a part in it opens on the act or the role.
    return [Part(title, s, note_id, content) for s in sentences if all(ask_claim.same(t, set(words(s))) for t in thing)
            and (re.match(rf"(?i:{_PART}s|{_LABEL}|works?|working)\b", s))][:1]


def _on(session: Session, thing: set[str], words: ask_claim.Words, but: str = "") -> list[Part]:
    """Each person once, by the first name, the note titled for the thing first; none that `but` (the last answer) named."""
    from tessellate.repo import visible_notes

    notes = [(row.id, row.content or "", set(words(study.note_title(row.content or ""))) | set(words(row.tags or ""))) for row in visible_notes.texts(session)]
    titled = {i for i, content, _ in notes if all(ask_claim.same(t, set(words(study.note_title(content)))) for t in thing)}
    found: dict[str, Part] = {}
    for part in (p for note in sorted(notes, key=lambda n: n[0] not in titled) for p in _parts(note, thing, words)):
        if not re.search(rf"\b{re.escape(part.name.split()[0])}\b", but):
            found.setdefault(part.name.split()[0].lower(), part)
    return list(found.values())


def _line(notes: list[Part]) -> str:
    """The people one sentence names, then the sentence and its note."""
    names = realise.join_items([p.name for p in notes])
    return f"{names}: {ask_focus.quoted(notes[0].sentence)}, {ask_focus._cited(notes[0].note_id, notes[0].content)}"  # noqa: SLF001


def _told(parts: list[Part]) -> str:
    groups: dict[tuple[int, str], list[Part]] = {}
    for part in parts:
        groups.setdefault((part.note_id, part.sentence), []).append(part)
    lines = [_line(group) for group in groups.values()]
    return f"{lines[0]}." if len(lines) == 1 else f"{realise.count_word(len(parts)).capitalize()} people:\n\n" + "\n".join(f"- {line}" for line in lines)


def _thing(text: str, words: ask_claim.Words) -> set[str]:
    stems = {w for w in words(text) if w}
    return stems - {s for k in _KIND for s in words(k)} - _KIND


def _of_it(question: str) -> re.Match | None:
    """The question read as one about "it", or about nothing named."""
    asked = _ASKED.match(question or "") or _INVOLVED.match(question or "")
    return asked if asked and _IT.match(asked.groupdict().get("thing") or "it") else None


def followed(session: Session, question: str, history: list[dict] | None, words: ask_claim.Words | None) -> str:
    """"Who is on it?" and "who else is involved?" read of the note the last answer led with; "" for any other question."""
    from tessellate.repo import visible_notes

    asked = _of_it(question)
    if words is None or not asked:
        return ""
    rows = visible_notes.by_ids(session, [i for i in ask_focus._framed(history).get("note_ids") or [] if type(i) is int][:1])  # noqa: SLF001
    thing = _thing(study.note_title(rows[0].content or ""), words) if rows else set()
    if not thing:
        return ""
    before = str((history or [{}])[-1].get("answer") or "") if asked["else"] else ""
    parts = _on(session, thing, words, before)
    if not parts:
        return f"Your notes name nobody {'else ' if before else ''}on it, going by {ask_focus._cited(rows[0].id, rows[0].content or '').removeprefix('from ')}."  # noqa: SLF001
    return _told(parts)


#: "Who is on leave", "who is off sick": the state in the words the notes give it.
_IN_A_STATE = re.compile(rf"{ASK_LEAD}who{_IS} (?:currently |still )?(?P<state>(?:on|off|away|out|back|in|at)\b.*?)(?: (?:today|now|right now|at the moment|this week))?[?.!\s]*$", re.I)
#: "Is Priya around", "is Sam away this week": where a person is.
_ABOUT_HERE = re.compile(rf"{ASK_LEAD}is (?P<name>[a-z][\w'’-]+) (?:around|about|here|available|away|off|in|out|free|back)(?: (?:today|now|right now|at the moment|tomorrow|this week|next week))?[?.!\s]*$", re.I)
_WHERE = r"(?:is|'s|’s) (?:currently |now |still )?(?:on|off|away|out|back|in|at|working from)\b"


def _stated(session: Session, name: str, rest: str) -> list[Part]:
    """The sentences that say where a person is, the newest note first."""
    from tessellate.repo import visible_notes

    read = re.compile(rf"\b(?P<name>{name}) {rest}")
    rows = sorted(visible_notes.texts(session), key=lambda row: -row.id)
    return [Part(m["name"], s, row.id, row.content or "") for row in rows for s in ask_focus._sentences(row.content or "") if (m := read.search(s))]  # noqa: SLF001


def _whereabouts(session: Session, question: str) -> list[Part]:
    """"Who is on leave" by the state, "is Priya around" by the person."""
    if asked := _IN_A_STATE.match(question or ""):
        found = _stated(session, _NAME, rf"(?:is|'s|’s) (?:currently |now |still )?(?i:{re.escape(asked['state'])})\b")
        return [p for p in found if promises_read.is_person(p.name, frozenset(), opens=True)]
    asked = _ABOUT_HERE.match(question or "")
    if not asked:
        return []
    name = rf"(?i:{re.escape(asked['name'])})"
    named = [p for p in _stated(session, name, r"\w") if p.name[:1].isupper() and promises_read.is_person(p.name, frozenset(), opens=True)]
    return _stated(session, name, _WHERE)[:1] or [p._replace(sentence="") for p in named[:1]]


def _whereabouts_said(parts: list[Part]) -> str:
    """One person's state is the sentence itself; "Priya: Priya is on leave" says it twice."""
    one = parts[0]
    if not one.sentence:
        return f"Your notes don't say where {one.name} is. The last to name them is {ask_focus._cited(one.note_id, one.content).removeprefix('from ')}."  # noqa: SLF001
    return f"{one.sentence.rstrip('.')}, {ask_focus._cited(one.note_id, one.content)}." if len(parts) == 1 else _told(parts)  # noqa: SLF001


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:  # noqa: ARG001
    """(the answer, the note it quotes first, the thing) for "who is on the Harbor project"; None when no note names anybody on it."""
    if parts := _whereabouts(session, question):
        return _whereabouts_said(parts), parts[0].note_id, parts[0].name.lower()
    asked = _ASKED.match(question or "")
    thing = _thing(asked["thing"], words) if asked and not _IT.match(asked["thing"]) else set()
    parts = _on(session, thing, words) if thing else []
    return (_told(parts), parts[0].note_id, " ".join(sorted(thing))) if parts else None
