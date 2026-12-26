"""A document made out of notes, with nothing written for the person: "make a document from my notes about Porto" (L-chat-8402).

Writing new prose needs a model; putting what the notes already say on one page does not. Each note is a section in its own
words under its own name, with a link back to it, saved on Confirm like any document. The notes themselves are left as they are."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai.question_uncategorised import _NOTES
from tessellate.ai import realise
from tessellate.core.request_words import ACT_LEAD

_DOC = r"(?:a |an |one |the |my )?(?:new |single |long |short |summary )*(?:document|doc|report|write-?up)"
#: What the notes are on, before or after the word: "my Porto notes", "my notes about Porto", "the notes tagged #travel".
_WHICH = rf"(?:(?:all |some |a few |a couple |several |a bunch )(?:of )?)?(?:my |the |these |those |our )?(?:(?P<x>(?!about\b|on\b)[^:]+?) )?{_NOTES}(?: (?:about|on|for|from|tagged|of|with) (?P<y>[^:]+?))?"
_FORMS = tuple(re.compile(ACT_LEAD + p + r"\W*$", re.I) for p in (
    rf"(?:make|create|write|draft|start|build|put together)(?: me)? {_DOC} (?:from|out of|of|with|using|based on) {_WHICH}",
    rf"(?:turn|make|combine|merge|join|gather|collect|compile|put|copy) {_WHICH}(?: together| up)? (?:into|in|as|to) {_DOC}",
))
_ANY = re.compile(r"^(?:all|some|any|few|a few|other|recent|latest|different|various|two|three|four|five|own)?$", re.I)


def read(text: str) -> dict | None:
    """The act, with what the notes are to be on ("" when that was not said)."""
    for form in _FORMS:
        if found := form.match(text):
            about = re.sub(r"^(?:the|my) ", "", (found["y"] or found["x"] or "").strip(" .\"“”#"), flags=re.I)
            return {"intent": "make_document", "title": "", "body": "", "about": "" if _ANY.match(about) else about}
    return None


def _section(name: str, content: str, note_id: int) -> str:
    """One note under its name: a heading of its own is not said twice, and its deeper headings go below the section's."""
    lines = (content or "").strip().splitlines()
    if lines and lines[0].startswith("#") and lines[0].lstrip("# ").strip() == name:
        lines = lines[1:]
    body = re.sub(r"^#{1,5}(?= )", lambda m: m[0] + "#", "\n".join(lines).strip(), flags=re.M)
    return f"## {name}\n\n{body}\n\n[Open the note](#/notes/{note_id})".replace("\n\n\n\n", "\n\n")


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The card that makes it, naming the notes it takes; or the one thing still to be said."""
    about = parsed["about"]
    if not about:
        return {"line": "Which notes? Name what they are on, like “make a document from my notes about the garden”, and I'll put them on one page."}
    notes = [n for n in c["notes_about"](session, about, False) if not n.is_private]
    if not notes:
        return {"line": f"None of your notes mention “{about}”, so there is nothing to put in it yet. [Documents](#/docs) has a blank one to start from."}
    names = [c["note_title"](n.content or "") for n in notes]
    title = about[:1].upper() + about[1:]
    body = "\n\n".join(_section(name, n.content, n.id) for name, n in zip(names, notes, strict=True))
    many = len(notes) > 1
    label = f"Save the document “{title}” from {realise.count_word(len(notes))} {'notes' if many else 'note'}"
    shown = realise.join_items([f"“{n}”" for n in names[:4]] + ([f"{len(names) - 4} more"] if len(names) > 4 else []))
    return {
        "line": f"{shown} on one page, in your own words{', each' if many else ''} with a link back to the note. {c['confirm'](label)}",
        "card": c["card"](label, [{"name": "create_document", "arguments": {"title": title, "content": body}}], [], names),
    }
