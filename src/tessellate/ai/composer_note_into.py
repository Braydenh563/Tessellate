"""One of the person's notes made over: "turn my standup note into an email to the team", "my garden note as a checklist".

The writing tools worked on text pasted after a colon; a note named instead was told that writing needs a model
(L-chat-8402). The words stay the note's own, so nothing here can say what the note does not. None when the ask names
no such shape or no one note, and the older readers have it.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import composer_draft_letters as letters
from tessellate.ai import composer_openlinks, composer_write, study
from tessellate.core import task_line
from tessellate.core.database import Entry

_LEAD = r"^(?:(?:please|can you|could you|pls|and|now|so|ok|okay),? )*"
_SHAPE = r"(?P<shape>e-?mail|letter|text(?: message)?|message|check ?list|to-?do list|bullet(?:s| points?| list)?|numbered list|steps|poem|haiku|song|story)"
_TO = r"(?: (?:to|for) (?P<who>(?:my |the )?[\w' -]{2,40}?))?"
_NOTE = r"(?P<note>(?:my |the |our )?[\w'&, -]{2,60}?) notes?"
_READ = (
    re.compile(rf"{_LEAD}(?:turn|rewrite|make|convert|change|put|redo|write) {_NOTE} (?:in ?to|as|up as) (?:an? |the )?(?:\w+ )??{_SHAPE}{_TO}[?.!\s]*$", re.I),
    re.compile(rf"{_LEAD}(?:write|draft|make|create|compose|send)(?: me)? (?:an? |the )?(?:\w+ )??{_SHAPE}{_TO} (?:from|using|based on|out of|about|with) {_NOTE}[?.!\s]*$", re.I),
)
_VERSE = re.compile(r"poem|haiku|song|story", re.I)


def _lines(body: str) -> list[str]:
    """The note's own lines, or its sentences when it is prose."""
    lines = [re.sub(rf"^\s*(?:[-*•]|\d+[.)])\s*(?:{task_line.BOX}\s*)?", "", x).strip() for x in body.split("\n") if x.strip()]
    return lines if len(lines) > 1 else [s.rstrip(".") for s in composer_write.sentences(body)]


def _letter(shape: str, who: str, title: str, body: str) -> str:
    kind = "text" if re.match(r"text|message", shape, re.I) else "letter" if shape.lower() == "letter" else "email"
    asked = f"write {'an' if kind == 'email' else 'a'} {kind}{f' to {who}' if who else ''}"
    ask = letters.Ask(asked, asked.lower())
    return letters.render(ask, letters.Letter(title, [body], "Thanks"))


def _made(shape: str, who: str, title: str, body: str) -> str:
    low = shape.lower()
    if re.match(r"e-?mail|letter|text|message", low):
        return _letter(shape, who, title, body)
    lines = _lines(body)
    if _VERSE.search(low):
        return f"A {low} in new words needs a model, connected in Settings, [Models](#/settings/models). Here is the note set out in short lines:\n\n" + "\\\n".join(lines)
    if re.match(r"check|to-?do", low):
        return "\n".join(f"- [ ] {line}" for line in lines)
    if re.match(r"number|steps", low):
        return "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1))
    return "\n".join(f"- {line}" for line in lines)


def answer(session: Session, typed: str) -> str | None:
    """The note, in the shape asked for, with the note named under it."""
    asked = next((m for pattern in _READ if (m := pattern.match(" ".join((typed or "").split())))), None)
    ids = composer_openlinks._titled(session, asked["note"]) if asked else []  # noqa: SLF001
    if not ids:
        return None
    content = session.get(Entry, ids[0]).content or ""
    title = study.note_title(content)
    first, _, rest = content.strip().partition("\n")
    body = (rest if rest.strip() else re.sub(r"^#+\s*", "", first)).strip()
    if not body:
        return None
    return f"{_made(asked['shape'], (asked['who'] or '').strip(), title, body)}\n\nIn the words of your note [**{title}**](#/notes/{ids[0]})."
