"""More slash commands (L-chat-851; the owner's 2026-10-12 list): the exact
ones (`/edited`, `/with`, `/starred`, `/thisweek`, `/onthisday`,
`/questions`) and the ones that are a sentence in disguise (`/time`, `/open`,
`/new`, `/list`).

**A sentence command has no answer of its own.** `/time perth` is "what's
the time in perth" to the whole turn (`slash.spoken`, read where the question
is cleaned), so the typed command and the plain words are one path: the same
clock, the same note finder, the same Confirm step before a note is made
(every act waits for consent). Typed bare, or with an argument it cannot
read, it says how to type it (`GUIDE`).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from tessellate.ai import realise, slash_list, slash_make
from tessellate.ai.slash_more import (
    SHOWN,
    _day,
    _made,
    _more,
    _newest,
    _notes,
    _pinned,
    _rows,
    _when_said,
    _window,
    note_title,
)

#: The kinds `/list` names, and the words the composer's own lists answer to (`slash_list`).
LIST_KINDS = slash_list.KINDS
_LIST_GUIDE = (
    "Say which kinds: /list notes, documents, boards, mind maps, reminders or files, or meetings, one or several, "
    "then edited and a span, with a word or phrase. /list notes and documents edited last week with invoice."
)


def _list_said(arg: str) -> str | None:
    """Only a plain single kind is a sentence; several kinds, a span or a phrase are `slash_list`'s own."""
    kind = slash_list.plain_kind(arg)
    return f"list my {kind}" if kind else None


#: Each sentence command: the sentence its argument makes (None when the
#: argument cannot be read), and what it says then.
SAID: dict[str, Callable[[str], str | None]] = {
    "time": lambda arg: f"what's the time in {arg}" if arg else "what time is it",
    "open": lambda arg: f"open {arg}" if arg else None,
    "new": lambda arg: f"create a note: {arg}" if arg else None,
    "list": _list_said,
    **slash_make.SAID,
    **slash_make.PLACED,
}
GUIDE = {
    "open": "Say which note: /open dentist opens the note that name fits best.",
    "new": "Say what the note holds: /new buy milk and eggs. The first line becomes its title, and nothing is made until you confirm.",
    "list": _LIST_GUIDE,
    **slash_make.GUIDE,
}


def _guide(name: str) -> Callable[[Session, str, datetime], str]:
    return lambda session, arg, now: GUIDE[name]


def _edited(session: Session, arg: str, now: datetime) -> str:
    """What a person changed in the span: `edited_at`, which a view, a pin or
    the AI's filing never moves (`manager.mark_edited`)."""
    if not arg.strip():
        return "Say when: /edited today, /edited yesterday, /edited last week or /edited since 3 October."
    span = _window(arg.strip(), now.date())  # noqa: SLF001
    if span is None:
        return f"I couldn't read “{arg.strip()}” as a day or a span. Try /edited yesterday, /edited last week or /edited in March."
    start, end, phrase = span
    entry, _ = _notes()
    rows = _newest(
        session,
        entry.edited_at >= datetime.combine(start, datetime.min.time()),
        entry.edited_at < datetime.combine(end + timedelta(days=1), datetime.min.time()),
        order=entry.edited_at.desc(),
    )
    when = _when_said(phrase)  # noqa: SLF001
    if not rows:
        return f"You edited no notes {when}."
    return f"You edited {realise.count_noun(len(rows), 'note')} {when}:\n\n{_rows(session, rows)}{_more(len(rows))}"


def _with(session: Session, arg: str, now: datetime) -> str:
    """The notes that hold the word or the quoted phrase, each with the line
    it sits on (`/find` wants every word anywhere; this wants them together)."""
    said = " ".join(arg.strip().strip("\"'“”‘’").split())
    if not said:
        return "Say the word or phrase: /with invoice, or /with \"night guard\" for the two words together."
    entry, _ = _notes()
    rows = _newest(session, func.lower(entry.content).contains(said.lower(), autoescape=True))
    if not rows:
        return f"No note holds “{said}”."
    shown = []
    for row in rows[:SHOWN]:
        lines = [" ".join(line.lstrip("#-*> \t").split()) for line in (row.content or "").splitlines() if said.lower() in line.lower()]
        quoted = "; ".join(f"“{line[:160]}”" for line in lines[:2])
        shown.append(f"- [**{note_title(row.content or '') or 'Untitled'}**](#/notes/{row.id}): {quoted}")
    lead = f"One note holds “{said}”:" if len(rows) == 1 else f"{realise.count_noun(len(rows), 'note').capitalize()} hold “{said}”:"
    return lead + "\n\n" + "\n".join(shown) + _more(len(rows))


def _thisweek(session: Session, arg: str, now: datetime) -> str:
    return _made(session, "this week", now)  # noqa: SLF001


def _onthisday(session: Session, arg: str, now: datetime) -> str:
    entry, _ = _notes()
    today = now.date()
    rows = _newest(
        session,
        extract("month", entry.created_at) == today.month,
        extract("day", entry.created_at) == today.day,
        entry.created_at < datetime(today.year, 1, 1),
    )
    if not rows:
        return f"You wrote nothing on {_day(now)} in earlier years."
    shown = "\n".join(f"- {row.created_at.year}: [**{note_title(row.content or '') or 'Untitled'}**](#/notes/{row.id})" for row in rows[:SHOWN])
    return f"On {_day(now)} in earlier years you wrote {realise.count_noun(len(rows), 'note')}:\n\n{shown}{_more(len(rows))}"


#: A line that asks: it ends in a question mark and has two words at least
#: (a lone "?" or "Why?" in a table is not something to come back to).
_ASKS = re.compile(r"^[ \t]*(?:[-*>#]+[ \t]+)?(\S[^\n?]*[ \t][^\n?]*\?)[ \t]*$", re.M)


def _questions(session: Session, arg: str, now: datetime) -> str:
    found = []
    for row in _newest(session, _notes()[0].content.contains("?")):
        title = note_title(row.content or "") or "Untitled"
        found += [(line.strip(), row.id, title) for line in _ASKS.findall(row.content or "")[:3]]
    if not found:
        return "No line in your notes ends in a question mark."
    lead = "One question in your notes:" if len(found) == 1 else f"{realise.count_word(len(found)).capitalize()} questions in your notes:"
    shown = "\n".join(f"- “{line[:160]}” in [**{title}**](#/notes/{note})" for line, note, title in found[:SHOWN])
    return f"{lead}\n\n{shown}{_more(len(found))}"


RUN: dict[str, Callable[[Session, str, datetime], str]] = {
    "edited": _edited,
    "with": _with,
    "starred": _pinned,
    "thisweek": _thisweek,
    "onthisday": _onthisday,
    "questions": _questions,
    "time": lambda session, arg, now: "",  # every /time is a sentence, bare too: never run
    **{name: (lambda session, arg, now: "") for name in slash_make.PLACED},  # sentences bare too (L-chat-1112)
    **{name: _guide(name) for name in GUIDE},
    "list": lambda session, arg, now: slash_list.run(session, arg, now, _LIST_GUIDE),
}


_ASK = r"^(?:which|what|whats|show|list|give|any|do|are|find)\b"
_MINE = r"\b(?:in|from|across|of) (?:my|the) notes?\b"
#: The same commands in ordinary words (L-chat-855: "one registry, two entrances").
#: Each names the notebook, so "what questions should I ask the dentist" and
#: "which notes link to golf" stay questions for the composer.
INFERRED = (
    ("questions", re.compile(_ASK + r".*\bquestions?\b.*" + _MINE + r"|" + _ASK + r".*\bnotes?\b.*\b(?:have|has|with|contain|ask)\b.*\bquestions?\b"
                             r"|^what (?:open|unanswered) questions (?:do i have|have i (?:got|left|asked))\W*$", re.I)),
    ("onthisday", re.compile(r"^(?:(?:what|which|show|list|anything)\b.*\b)?(?:on )?this day(?: in (?:past|previous|earlier|other) years)?\W*$"
                             r"|^(?:what|which|show)\b.*\b(?:writing|wrote|write|notes?)\b.*\ba year ago today\W*$", re.I)),
    ("pinned", re.compile(_ASK + r".*\bnotes?\b.*\b(?:starred|favou?rited|bookmarked)\W*$", re.I)),
    ("help", re.compile(r"^(?:what|which|show|list)\b(?:(?! do(?:es)?\b).)*\b(?:slash )?commands\b(?: are there| can i (?:use|type)| do you (?:have|know))?\W*$", re.I)),
    ("orphans", re.compile(_ASK + r".*\bnotes?\b.*\b(?:(?:have|has|with) no links?|without (?:any )?links?|not linked|unlinked|nothing links to)\b", re.I)),
)
