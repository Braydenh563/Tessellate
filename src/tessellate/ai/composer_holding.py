"""What a note holds, not what it is about (lane NT, the owner 2026-12-13): "notes with a table" asks for the notes
and documents that CONTAIN a table, never notes "about table". A structural ask (a table, a checklist, a picture, a
code block, a link) is a content filter over the markdown, the same with a model or none (CHAT_PLAN decision 75):
each thing found linked, counted by its kind ("one note and one document"), or said plainly when none holds one.

`count_kinds` is the one way a count line names mixed kinds: the digest's openings read it too, so a document
is never counted as a note.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity, composer_frame, realise

#: (structure, the words that ask for it, how it is said, its markdown)
_STRUCTURES = (
    ("table", r"tables?", "a table", re.compile(
        r"^[ \t]*\|?[ \t]*:?-{2,}:?[ \t]*(?:\|[ \t]*:?-{2,}:?[ \t]*)+\|?[ \t]*$|<table\b", re.I | re.M)),
    ("checklist", r"check ?lists?|check ?boxes|to-?do lists?|tick ?boxes", "a checklist",
     re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+\[[ xX]\]", re.M)),
    ("picture", r"pictures?|images?|photos?|screenshots?|pics?", "a picture", re.compile(r"!\[[^\]]*\]\(|<img\b", re.I)),
    ("code", r"code(?: blocks?| snippets?)?|snippets? of code", "a code block", re.compile(r"^[ \t]*(?:```|~~~)", re.M)),
    ("link", r"links?|urls?|web ?links?|hyperlinks?", "a link",
     re.compile(r"\[[^\]]+\]\((?:https?:|mailto:|www\.)|\bhttps?://\S|\bwww\.\w|\[\[[^\]]+\]\]", re.I)),
)
_SAID = {name: said for name, _, said, _ in _STRUCTURES}
_MARK = {name: mark for name, _, _, mark in _STRUCTURES}
_WORDS = "|".join(f"(?P<{name}>{words})" for name, words, _, _ in _STRUCTURES)

#: "notes with a table", "which notes have tables", "do I have any documents containing a checklist": a holder
#: (notes, documents, anything) and a verb of holding. The holder is required, so "the board with the arrows" and
#: "my kitchen table" stay with their own readers.
_ASKED = re.compile(
    r"^(?:(?:can|could) you |please )*(?:(?:show|list|find|give|get|pull up|bring up)(?: me)? |which |what |"
    r"(?:do|did) i have |have i got |are there |is there )?(?:any |all |some )?(?:of )?(?:my |the )?"
    r"(?P<holder>notes?|entries|documents?|docs?|pages?|things|anything|everything|stuff)"
    r"(?: (?:do i have|i have|have i got|i wrote|i made|i saved))?"
    r" (?P<verb>with(?:in)?|containing|contain|contains|that (?:have|has|contain|contains|include|includes|hold|holds)|"
    r"which (?:have|has|contain|contains)|having|holding|have|has|including|include)"
    rf" (?:a |an |any |some |the |one or more )?(?:{_WORDS})(?: in (?:it|them))?$",
    re.I,
)


def asked(text: str) -> tuple[str, bool] | None:
    """(the structure, documents only) for a structural ask, else None."""
    said = " ".join(str(text or "").replace("?", " ").split()).rstrip(".!").strip()
    found = _ASKED.match(said)
    if not found:
        return None
    structure = next(name for name, _, _, _ in _STRUCTURES if found.group(name))
    if structure == "link" and re.search(r"\b(?:have|has|having)\b", found.group("verb"), re.I):
        return None  # "which notes have links" is the notes linked to others (the links reader), not a URL in the text
    return structure, found.group("holder").lower().startswith(("document", "doc", "page"))


def holds(text: str, structure: str) -> bool:
    """Whether markdown `text` holds `structure`: a table is its separator row (`|---|---|`) or `<table>`, never
    the word "table" or a lone `---` rule."""
    return bool(_MARK[structure].search(text or ""))


#: How a count names each kind ("one mind map", "two code files").
_NOUN = {"map": "mind map", "code": "code file"}


def count_kinds(kinds: list[str]) -> str:
    """"one note and one document", "three notes": each kind counted, notes first, in the order seen after."""
    counts: dict[str, int] = {}
    for kind in sorted(kinds, key=lambda k: k != "note"):
        counts[kind] = counts.get(kind, 0) + 1
    return realise.join_items([realise.count_noun(n, _NOUN.get(k, k)) for k, n in counts.items()])


def _found(session: Session, structure: str, documents_only: bool) -> list[tuple[str, int, str]]:
    """(kind, id, name) for each note and document holding `structure`, newest first."""
    from tessellate.core.database import Attachment, Document, Entry

    found: list[tuple[str, int, str]] = []
    if not documents_only:
        notes = session.scalars(select(Entry).where(Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == False)  # noqa: E712
                                .order_by(Entry.created_at.desc(), Entry.id.desc())).all()
        pictured = set(session.scalars(select(Attachment.entry_id).where(Attachment.mime.like("image/%")))) if structure == "picture" else set()
        #: A list of names says each note's own title ("Open “random ahh sketch”"), never the prose "your X note".
        found += [("note", e.id, composer_frame.note_title(e.content) or activity._note_name(e.content)) for e in notes if holds(e.content, structure) or e.id in pictured]  # noqa: SLF001
    docs = session.scalars(select(Document).where(Document.deleted_at.is_(None)).order_by(Document.created_at.desc(), Document.id.desc())).all()
    #: A saved quiz or flashcard deck is a Document row too (repo/study.py), never a document the person wrote.
    found += [("document", d.id, (d.title or "Untitled").strip()) for d in docs if '"study"' not in (d.properties or "") and holds(d.content, structure)]
    return found


_LISTED = 8


def answer(session: Session, typed: str) -> list[dict] | None:
    """The answer events for a structural ask, or None: the lead, each thing linked, its rows and chips."""
    read = asked(typed)
    if read is None:
        return None
    structure, documents_only = read
    found = _found(session, structure, documents_only)
    thing = _SAID[structure]
    if not found:
        where = "documents" if documents_only else "notes or documents"
        return [{"type": "answer", "delta": f"None of your {where} has {thing} in it."}]
    holder = count_kinds([k for k, _, _ in found])
    verb = f"has {thing} in it" if len(found) == 1 else f"have {thing} in them"
    links = [activity._link(k, i, name) for k, i, name in found[:_LISTED]]  # noqa: SLF001
    if len(found) > _LISTED:
        links.append(f"{realise.count_word(len(found) - _LISTED)} more")
    rows = [{"sentence": name, "note_id": i, "start": 0, "end": 0, "score": 1.0, "verdict": "supported", "label": name,
             "title": name, "kind": k, "said": "named"} for k, i, name in found[:_LISTED]]
    chips = [f"Open “{name.strip('“”')}”" for _, _, name in found[:2]]
    from tessellate.ai import grounding

    return [{"type": "answer", "delta": f"{holder.capitalize()} {verb}: {realise.join_items(links)}."},
            {"type": "grounding", "sentences": rows, "next": chips, "support": grounding.composed_support(None, rows), "exact": True}]
