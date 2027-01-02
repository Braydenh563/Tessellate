"""A note's backlinks with their sentence, and its unlinked mentions turned
into links in one click (GRAPH_PLAN KG1, INBOX 528).

Documents had both since DOCUMENTS_PLAN Phase 4 (`routes_documents._backlinks`);
a note had only a "mentions it" row with no sentence and nothing to press.
The scanner is shared (`entry/mentions.py`), so "a mention" means one thing
for both kinds.

**Its own router** because the link action writes through both
`routes_entries.update_entry` and `routes_documents.update_document` (the
revision, the wiki sync, the vector refresh, the conflict guard all live
there), and `routes_documents` already reads `routes_entries`: a third module
that reads both closes no import cycle.

**The span is checked here, not in the browser.** The offsets were taken
when the list was drawn; a source edited since answers 409 and is not
touched, because a stale offset rewrites the wrong words of somebody's note.
"""

from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_documents, routes_entries
from tessellate.entry.schemas import EntryUpdate
from tessellate.core.database import Entry, like_escape
from tessellate.core.deps import get_session
from tessellate.repo import documents as documents_repo, relations as relations_repo
from tessellate.entry import by_address, manager, manager_wiki
from tessellate.entry.manager_text import WIKI_LINK, plain_label
from tessellate.repo import notes as notes_repo
from tessellate.entry.mentions import (
    BACKLINK_ROWS_MAX,
    BACKLINK_SOURCES_MAX,
    MENTION_MIN_TITLE_CHARS,
    backlink_rows,
    backlink_spans,
)

router = APIRouter(prefix="/entries", tags=["entries"])



#: **A name with a square bracket in it cannot be written as a `[[link]]`.**
#: The wiki-link pattern is `[[` then up to 120 characters with no `[` or `]`
#: then `]]` (`manager.WIKI_LINK`, and the same in the editors and the
#: renderers), so `[[Plan [v2]]]` is not a link to anything: the Link button
#: rewrote the sentence, answered "Linked", and no link was ever stored
#: (measured: 0 links, the text changed). `|` and `#` are fine: they resolve
#: whole, as written (`[[C# basics]]` stored its link), so only the brackets
#: are refused, and the row says why instead of offering a button that lies.
LINK_UNSAFE = re.compile(r"[\[\]]")
LINK_UNSAFE_WHY = (
    "A name with a square bracket in it can't be written as a [[link]]. "
    "Rename the note without the bracket to link it."
)


def note_names(entry: Entry) -> list[str]:
    """What a note is called, as written: its opening line without the
    heading marker (what `find_by_wiki_name` resolves), then an imported
    note's file stem. A private note is never a link target, so it has none.
    """
    if entry.is_private:
        return []
    names: list[str] = []
    opening = manager_wiki.opening_name(entry.content)
    if 0 < len(opening) <= 120 and "[[" not in opening:
        names.append(opening)
    stem = (entry.source_path or "").rsplit("/", 1)[-1]
    stem = stem.removesuffix(".md").removesuffix(".markdown").strip()
    if stem and stem.casefold() not in {name.casefold() for name in names}:
        names.append(stem)
    return names


def _backlink_sources(session: Session, entry: Entry, names: list[str]) -> tuple[list[tuple[str, int, str, str]], set[int]]:
    """Every document and note whose text may name this one, by its name or its address, and the ids whose stored
    wiki link lands here."""
    likes = [f"%{like_escape(name)}%" for name in names] + [f"%#/{by_address.PATHS['note']}/{entry.id}%"]
    sources: list[tuple[str, int, str, str]] = []
    sources.extend(
        ("document", row.id, row.title or "Untitled", row.content or "")
        for row in documents_repo.mentioning_names(session, likes, BACKLINK_SOURCES_MAX)
    )
    #: The notes whose stored wiki link lands here, whatever they typed (a
    #: prefix of the name resolves too), and the notes whose text holds a name.
    linked_ids = set(relations_repo.wiki_sources(session, entry.id))
    note_rows = notes_repo.mentioning(
        session, likes, BACKLINK_SOURCES_MAX, linked_ids=linked_ids, except_id=entry.id
    )
    sources.extend(
        ("note", row.id, plain_label(row.content, 60) or "Untitled note", row.content or "")
        for row in note_rows
    )
    return sources, linked_ids


def _mention_spans(kind: str, label: str, content: str, names: list[str]) -> list[tuple[int, int]]:
    """Where `content` names this note, apart from a note's own title when that title is the name (L-general-481)."""
    own_title_end = len(content.partition("\n")[0]) if kind == "note" and label.casefold() in {n.casefold() for n in names} else 0
    spans: list[tuple[int, int]] = []
    for name in (n for n in names if len(n) >= MENTION_MIN_TITLE_CHARS):
        for span in backlink_spans(content, name)[1]:
            if span[0] >= own_title_end and not any(span[0] < end and start < span[1] for start, end in spans):
                spans.append(span)
    return sorted(spans)


def _sort_source(entry_id: int, kind: str, source_id: int, label: str, content: str, names: list[str], points_here) -> tuple[list[dict], list[dict]]:
    """(link rows, mention rows) for one source: its links here when it has any, else its unlinked mentions."""
    linked = [m.span() for m in WIKI_LINK.finditer(content) if points_here(m.group(1))]
    linked = sorted(linked + by_address.spans("note", entry_id, content))
    if linked:
        return backlink_rows(kind, source_id, label, content, linked), []
    spans = _mention_spans(kind, label, content, names)
    mentions: list[dict] = []
    for row in backlink_rows(kind, source_id, label, content, spans):
        ok = not LINK_UNSAFE.search(content[row["start"] : row["end"]])
        row["linkable"] = ok
        if not ok:
            row["why"] = LINK_UNSAFE_WHY
        mentions.append(row)
    return [], mentions


def _joined(session: Session, entry: Entry) -> set[tuple[str, int]]:
    """What this note already has a connection to, its own [[links]] and attachments included: Connections lists
    each as joined, so none is also offered under Mentioned, not linked."""
    joined = {("note", other) for link in relations_repo.touching(session, entry.id) for other in (link.source_entry_id, link.target_entry_id)}
    joined |= {("document", doc.id) for doc in documents_repo.attached_to_entry(session, entry.id)}
    for match in WIKI_LINK.finditer(entry.content or ""):
        target = manager_wiki.find_by_wiki_name(session, re.split(r"[|#]", match.group(1), maxsplit=1)[0].strip())
        if target is not None:
            joined.add(("note", target.id))
    return joined


def _backlinks(session: Session, entry: Entry) -> dict:
    names = note_names(entry)
    if entry.is_private:
        return {"name": "", "links": [], "mentions": []}
    resolved: dict[str, bool] = {}

    def points_here(raw: str) -> bool:
        #: `[[name|alias]]` and `[[name#part]]` name the note before the mark.
        name = re.split(r"[|#]", raw, maxsplit=1)[0].strip().casefold()
        if name not in resolved:
            resolved[name] = bool(name) and manager_wiki.find_by_wiki_name(session, name) is entry
        return resolved[name]

    sources, linked_ids = _backlink_sources(session, entry, names)
    joined = _joined(session, entry)
    links: list[dict] = []
    mentions: list[dict] = []
    for kind, source_id, label, content in sources:
        source_links, source_mentions = _sort_source(entry.id, kind, source_id, label, content, names, points_here)
        links.extend(source_links)
        if (kind, source_id) not in joined:
            mentions.extend(source_mentions)
    links += _sealed_sources(session, linked_ids)
    return {"name": names[0] if names else "", "links": links[:BACKLINK_ROWS_MAX], "mentions": mentions[:BACKLINK_ROWS_MAX]}


def _sealed_sources(session: Session, linked_ids: set[int]) -> list[dict]:
    """A source in a locked private space (INBOX 1727): the link is shown, as
    "A private note" with no sentence; its text is out of this read. Its own
    kind, so the window lends no sentence to the Connections row it matches."""
    return [
        {"kind": "private", "id": source_id, "title": manager.PRIVATE_SPACE_NOTE, "context": "", "locked": True}
        for source_id in sorted(manager.sealed_stand_ins(session, linked_ids))
    ]


@router.get("/{entry_id}/backlinks")
def entry_backlinks(entry_id: int, session: Session = Depends(get_session)) -> dict:
    """What links to this note and what names it without a link, each with
    the sentence it is said in."""
    return _backlinks(session, routes_entries._existing_entry(session, entry_id))


class MentionLinkIn(BaseModel):
    kind: Literal["note", "document"]
    id: int
    start: int = Field(ge=0)
    end: int = Field(gt=0)




def _mention_source_text(session: Session, entry: Entry, body: MentionLinkIn) -> str:
    """The text of the note or document the Link button was pressed on; 404 or 400 when it cannot be linked from."""
    if body.kind == "note":
        source = notes_repo.find(session, body.id)
        if source is None or source.is_deleted:
            raise HTTPException(status_code=404, detail="That note could not be found.")
        if source.is_private or source.id == entry.id:
            raise HTTPException(status_code=400, detail="That note can't be linked from here.")
        return source.content or ""
    document = documents_repo.find(session, body.id)
    if document is None or document.archived_at is not None:
        raise HTTPException(status_code=404, detail="That document could not be found.")
    return document.content or ""


@router.post("/{entry_id}/mentions/link")
def link_mention(entry_id: int, body: MentionLinkIn, session: Session = Depends(get_session)) -> dict:
    """Turn one unlinked mention into `[[the words as written]]`, saved
    through the source's own update route so the result is a stored wiki
    link with a revision behind it. The words are kept as the source wrote
    them: a name resolves whatever its case, and the sentence still reads."""
    entry = routes_entries._existing_entry(session, entry_id)
    names = {name.casefold() for name in note_names(entry)}
    text = _mention_source_text(session, entry, body)
    start, end = body.start, body.end
    words = text[start:end] if end <= len(text) and start < end else ""
    inside = any(s < end and start < e for s, e in (m.span() for m in WIKI_LINK.finditer(text)))
    if not words or words.casefold() not in names or inside:
        raise HTTPException(status_code=409, detail="That mention has moved since the list was drawn. Refresh the list.")
    if LINK_UNSAFE.search(words):
        # Not a stale offset, so not a 409, and nothing is rewritten.
        raise HTTPException(status_code=400, detail=LINK_UNSAFE_WHY)
    rewritten = f"{text[:start]}[[{words}]]{text[end:]}"
    if body.kind == "note":
        #: By keyword: `update_entry` takes the response and `If-Match`
        #: (B7), and a positional `session` landed in the wrong one.
        routes_entries.update_entry(
            body.id, EntryUpdate(content=rewritten), response=Response(), session=session, if_match=None
        )
    else:
        routes_documents.update_document(body.id, routes_documents.DocumentPatch(content=rewritten), session)
    return {"linked": True, "kind": body.kind, "id": body.id}
