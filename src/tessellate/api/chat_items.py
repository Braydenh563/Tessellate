"""Every stored item an answer reads or a question matches, as rows of Ask's
Matching records and Chat's sources, not only notes (the owner, 2026-12-13:
"documents and graphs and all items should appear in the matching records in
the ask tab and also as sources in the chat if they are relevant or are a
match, not just notes"; then "also diagrams and recordings and files and images
and more").

A row is an `EntryOut` with `kind` set and its own table's id, built from the
one search index's text for it (`search/index_read.py`), so a binned, private
or sealed item never shows. Boards and maps are rows of the notes table and
keep `chat_pool._source_boards`."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.api.schemas import EntryOut
from tessellate.core.database_base import utcnow
from tessellate.search import engine
from tessellate.search.index_read import indexed

#: The kinds a Document row is indexed as (`search/index_kinds._document_kind`), and each one's index source.
DOCUMENT_SOURCES = {"document": "documents", "diagram": "diagrams", "code": "code_files"}
DOCUMENT_KINDS = tuple(DOCUMENT_SOURCES)
#: Kinds no answer path reads yet, listed when their words hold the question's.
#: A saved chat is left out: the question asked again would list itself (L-chat-664).
LISTED_KINDS = ("file", "image", "recording", "bookmark", "reminder", "goal")
#: How many of them one question may list, as `chat_pool.MATCHED_SOURCES` caps the read ones.
LISTED_CAP = 3
#: What a card says it is.
LABELS = {
    "document": "Document", "diagram": "Diagram", "code": "Code file", "file": "File", "image": "Image",
    "recording": "Recording", "bookmark": "Bookmark", "reminder": "Reminder", "goal": "Goal",
}
#: A card shows the start of the item's words; the item opens for the rest.
PREVIEW_CHARS = 400


def holds_every(text: str, terms: list[str]) -> bool:
    """Every term is a word (or the start of one) in `text`."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return all(any(w.startswith(t.lower()) for w in words) for t in terms)


def _row(key: tuple[str, str, int], found: dict) -> EntryOut:
    kind, source, ref_id = key
    title = (found.get("title") or "").strip() or LABELS.get(kind, kind.title())
    body = (found.get("body") or "").strip()
    written = found.get("written") or ""
    return EntryOut(
        id=ref_id,
        content=body[:PREVIEW_CHARS],
        title=title,
        category=LABELS.get(kind, kind.title()),
        tags=[],
        ai_confidence=0,
        created_at=datetime.fromisoformat(written) if written else utcnow(),
        kind=kind,
        kind_source=source,
    )


def _rows(session: Session, keys: list[tuple[str, str, int]]) -> list[EntryOut]:
    """The rows for (kind, source, id) keys, in order, each once; one the index lacks is left out."""
    found = indexed(session, keys) if keys else {}
    return [_row(key, found[key]) for key in dict.fromkeys(keys) if key in found]


def document_rows(session: Session, notes: list[dict]) -> list[EntryOut]:
    """The documents, diagrams and code files the answer read (named, matched or
    made in the window asked about), never one the person attached: that keeps its chip."""
    ids = list(dict.fromkeys(n["id"] for n in notes if n.get("kind") == "document" and not n.get("attached")))
    return _rows(session, [(kind, source, i) for i in ids for kind, source in DOCUMENT_SOURCES.items()])


def matched_items(session: Session, terms: list[str], question: str) -> list[EntryOut]:
    """Files, images, recordings, bookmarks, reminders and goals whose own words
    (a name, a caption, read text, what was said) hold every term of the question.
    Found by the one search index and then checked whole, as `chat_pool._matched_rows`
    checks a document, so a partial match does not list one."""
    if not terms or len(question or "") > 300:
        return []
    hits = engine.search(session, " ".join(terms), kinds=list(LISTED_KINDS), limit=8, hybrid=False)
    keys = [(hit.kind, hit.source, hit.ref_id) for hit in hits]
    found = indexed(session, keys) if keys else {}
    kept = [k for k in dict.fromkeys(keys) if k in found and holds_every(f"{found[k]['title']} {found[k]['body']}", terms)]
    return [_row(key, found[key]) for key in kept[:LISTED_CAP]]


def ref(row) -> int | str:  # noqa: ANN001
    """How a saved Ask turn names a row: a note's (or a board's) id, or "kind:source:id"."""
    kind = getattr(row, "kind", None)
    return f"{kind}:{row.kind_source}:{row.id}" if kind and kind not in ("board", "map") else row.id


def rows_from_refs(session: Session, refs: list) -> dict[str, EntryOut]:
    """The item rows a saved turn named, by their ref, as they read now."""
    keys = []
    for item in refs:
        kind, source, ref_id = (str(item).split(":") + ["", ""])[:3] if isinstance(item, str) else ("", "", "")
        if kind and source and ref_id.isdigit():
            keys.append((kind, source, int(ref_id)))
    return {ref(row): row for row in _rows(session, keys)}
