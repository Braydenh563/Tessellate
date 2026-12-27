"""Documents: the rows, their history (`DocumentRevision`) and the log of
accepted AI edits (`DocumentAiEdit`). The resource behind `api/routes_documents.py`
(INBOX 1499, row 3a); see `repo/__init__.py` for the rules every repository
keeps (flush, never commit).

The bin and shelf guards are `repo/content.py`'s (`DOCUMENTS.writable`,
`unshelved`); this module is the reads and the plain writes. A policy number
(how long a sitting lasts, how many entries a history keeps) is the route's to
name and is passed in, so it is defined where it is read.
"""

from __future__ import annotations

import hashlib
import logging
import re
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy import delete as sa_delete
from sqlalchemy.orm import Session

from tessellate.core import sealed_files
from tessellate.core.database import (
    LIKE_ESCAPE,
    Document,
    DocumentAiEdit,
    DocumentAskTurn,
    DocumentLink,
    DocumentRevision,
    like_escape,
    utcnow,
)
from tessellate.entry import private_files, private_words
from tessellate.repo import Invalid, NotFound
from tessellate.repo.references import like_part

logger = logging.getLogger(__name__)

MISSING = "That document could not be found."
NO_REVISION = "That revision could not be found."
NO_AI_EDIT = "That AI edit could not be found."

#: Newest first: how every document list is read.
_NEWEST = (Document.updated_at.desc(), Document.id.desc())


# --- documents -----------------------------------------------------------------


def find(session: Session, document_id: int) -> Document | None:
    return session.get(Document, document_id)


def get(session: Session, document_id: int) -> Document:
    document = find(session, document_id)
    if document is None:
        raise NotFound(MISSING)
    return document


def get_any(session: Session, document_id: int) -> Document:
    """The document, binned or not: the bin's purge reads this."""
    from tessellate.entry.bin import including_binned

    with including_binned(session):
        document = session.get(Document, document_id)
    if document is None:
        raise NotFound(MISSING)
    return document


def create(session: Session, *, title: str, content: str, file_type: str, from_note_id: int | None = None, from_file: str | None = None) -> Document:
    """A new document with its id; the route logs and commits. Refused when words are expanded from a private note."""
    if private_words.private_source(session, [from_note_id]) and content.strip():
        raise Invalid("A private note's words stay in the note: make it public to expand it.")
    if private_files.is_private_source(session, from_file):
        raise Invalid("That picture or file is private, so its words stay private: save them as a note.")
    document = Document(title=title, content=content, file_type=file_type)
    session.add(document)
    session.flush()
    return document


#: Deeper than any real outline and short enough that a corrupt chain (a
#: cycle written by hand into the file) ends the walk rather than the request.
MAX_DEPTH = 64


def pages_above(session: Session) -> dict[int, int | None]:
    """The page each page is directly under."""
    return {row_id: parent_id for row_id, parent_id in session.execute(select(Document.id, Document.parent_id))}


def parents(session: Session, document: Document) -> list[Document]:
    """The live documents above this one, root first: the breadcrumb (D14).
    A parent this request cannot see (binned, or another space's) ends it."""
    chain: list[Document] = []
    seen = {document.id}
    parent_id = document.parent_id
    while parent_id is not None and parent_id not in seen and len(chain) < MAX_DEPTH:
        parent = session.get(Document, parent_id)
        if parent is None:
            break
        chain.append(parent)
        seen.add(parent.id)
        parent_id = parent.parent_id
    return chain[::-1]


def would_cycle(session: Session, document_id: int, parent_id: int) -> bool:
    """Whether putting `document_id` under `parent_id` makes a loop: the
    parent is the document itself or one of its own sub-pages. Read through
    the bin too, so a binned middle page cannot hide a loop until restored."""
    from tessellate.entry.bin import including_binned

    seen: set[int] = set()
    with including_binned(session):
        current: int | None = parent_id
        while current is not None and current not in seen and len(seen) < MAX_DEPTH:
            if current == document_id:
                return True
            seen.add(current)
            row = session.get(Document, current)
            current = row.parent_id if row is not None else None
    return current is not None


def subtree(session: Session, document_id: int) -> list[Document]:
    """Every document under this one, at any depth, binned ones included
    (the caller filters): what binning, restoring and purging a parent reach."""
    from tessellate.entry.bin import including_binned

    found: list[Document] = []
    frontier, seen = [document_id], {document_id}
    with including_binned(session):
        while frontier and len(found) < 10_000:
            rows = list(session.scalars(select(Document).where(Document.parent_id.in_(frontier))))
            rows = [r for r in rows if r.id not in seen]
            seen.update(r.id for r in rows)
            found.extend(rows)
            frontier = [r.id for r in rows]
    return found


def page(
    session: Session, *, term: str, since: datetime | None, until: datetime | None, limit: int, offset: int
) -> tuple[list[Document], int]:
    """A page of the live (unshelved) documents, newest edit first, and how
    many match in all. `term` is a case-insensitive substring of the title or
    the text; `since` and `until` bound the last edit (until exclusive). The
    count reads the same filters as the page, so a caller paging a search
    never loops past the end of its own results."""
    filters = [Document.archived_at.is_(None)]
    if since is not None:
        filters.append(Document.updated_at >= since)
        if until is not None:
            filters.append(Document.updated_at < until)
    if term:
        like = f"%{like_escape(term)}%"
        filters.append(Document.title.ilike(like, escape=LIKE_ESCAPE) | Document.content.ilike(like, escape=LIKE_ESCAPE))
    total = session.scalar(select(func.count(Document.id)).where(*filters)) or 0
    rows = session.scalars(select(Document).where(*filters).order_by(*_NEWEST).limit(limit).offset(offset))
    return list(rows), total


def live(session: Session, *, limit: int, file_type: str | None = None) -> list[Document]:
    """The unshelved documents, newest edit first, of one file type when
    given: the Contents index and the replace-everywhere scan read this."""
    query = select(Document).where(Document.archived_at.is_(None))
    if file_type:
        query = query.where(Document.file_type == file_type)
    return list(session.scalars(query.order_by(*_NEWEST).limit(limit)))


def made_between(session: Session, since, until, limit: int) -> list[Document]:  # noqa: ANN001
    """The documents made on the days `since` to `until` (both kept), not in
    the bin or on the shelf, newest first: a date answer counts them with the
    notes of the days (INBOX 1739)."""
    from datetime import time, timedelta

    start, end = datetime.combine(since, time(0)), datetime.combine(until + timedelta(days=1), time(0))
    return list(session.scalars(
        select(Document)
        .where(Document.deleted_at.is_(None), Document.archived_at.is_(None), Document.created_at >= start, Document.created_at < end)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(limit)
    ))


def mentioning(session: Session, document_id: int, like: str, limit: int) -> list[Document]:
    """Other unshelved documents whose text matches the LIKE pattern, for
    backlinks."""
    return list(session.scalars(
        select(Document)
        .where(Document.id != document_id, Document.archived_at.is_(None), Document.content.ilike(like, escape=LIKE_ESCAPE))
        .order_by(*_NEWEST)
        .limit(limit)
    ))


def recent(session: Session, limit: int) -> list[Document]:
    """The documents not in the bin, newest edit first, shelved ones too: the
    chat's title match reads this."""
    return list(session.scalars(
        select(Document).where(Document.deleted_at.is_(None)).order_by(Document.updated_at.desc()).limit(limit)
    ))


def title_of(session: Session, document_id: int) -> str | None:
    """A document's title, or None when it is gone or binned."""
    return session.scalar(select(Document.title).where(Document.id == document_id, Document.deleted_at.is_(None)))


def mentioning_any(session: Session, words: list[str], limit: int) -> list[Document]:
    """Documents whose title or text holds any of the words, newest edit first:
    one OR across the words, not one scan per word (the chat's related panel)."""
    return list(session.scalars(
        select(Document)
        .where(or_(*(
            col.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE)
            for col in (Document.title, Document.content)
            for word in words
        )))
        .order_by(Document.updated_at.desc())
        .limit(limit)
    ))


def by_ids(session: Session, ids: set[int] | list[int]) -> list[Document]:
    """The documents with these ids (none for an empty set, with no query)."""
    if not ids:
        return []
    return list(session.scalars(select(Document).where(Document.id.in_(ids))))


def largest_id(session: Session) -> int | None:
    """The id of the document with the most text: the bench opens it."""
    return session.scalar(select(Document.id).order_by(func.length(Document.content).desc()).limit(1))


def mentioning_names(session: Session, likes: list[str], limit: int) -> list[Document]:
    """Unshelved documents whose text matches any of the LIKE patterns, newest
    edit first: a note's backlinks from documents, under every name it has."""
    return list(session.scalars(
        select(Document)
        .where(Document.archived_at.is_(None), or_(*[Document.content.ilike(like, escape=LIKE_ESCAPE) for like in likes]))
        .order_by(*_NEWEST)
        .limit(limit)
    ))


def mention_rows(session: Session, likes: list[str]):  # noqa: ANN201
    """Per unshelved document whose text matches any LIKE pattern, newest edit
    first: (id, title, content, then one flag per pattern, in order), so one scan
    answers every label. `like`, not `ilike`: SQLite folds ASCII case already and
    `ilike` copies every row's text once per pattern (74 ms against 35 ms over 60
    labels on 500 notes, same answers)."""
    flags = [Document.content.like(like, escape=LIKE_ESCAPE) for like in likes]
    return session.execute(
        select(Document.id, Document.title, Document.content, *[f.label(f"m{i}") for i, f in enumerate(flags)])
        .where(Document.archived_at.is_(None), or_(*flags))
        .order_by(*_NEWEST)
    )


def attached_to_entry(session: Session, entry_id: int) -> list[Document]:
    """The documents a note is attached to, by title."""
    return list(session.scalars(
        select(Document)
        .join(DocumentLink, DocumentLink.document_id == Document.id)
        .where(DocumentLink.entry_id == entry_id)
        .order_by(Document.title)
    ))

def link_pairs(session: Session, entry_ids) -> list:  # noqa: ANN001
    """Every (document_id, entry_id) saved link to one of these notes: the
    graph's document edges."""
    return list(session.execute(
        select(DocumentLink.document_id, DocumentLink.entry_id).where(DocumentLink.entry_id.in_(entry_ids))
    ))


def unshelved(session: Session, limit: int) -> list[Document]:
    """The unshelved documents, newest edit first, up to `limit`: the graph's
    document nodes."""
    return list(session.scalars(
        select(Document).where(Document.archived_at.is_(None)).order_by(Document.updated_at.desc()).limit(limit)
    ))


def held(session: Session, ids) -> list[Document]:  # noqa: ANN001
    """These documents that are not in the bin."""
    return list(session.scalars(select(Document).where(Document.id.in_(ids), Document.deleted_at.is_(None))))


def pinned(session: Session) -> list[Document]:
    """The documents not in the bin that hold a graph position."""
    return list(session.scalars(
        select(Document).where(Document.deleted_at.is_(None), Document.graph_pin_x.is_not(None))
    ))

def listing(session: Session, like: str | None, limit: int) -> list[Document]:
    """Every document not on the shelf, newest edit first (a shelved one is
    listed by `shelved`, once); `like` (an escaped LIKE pattern) narrows to a
    title or text match: the Library's document rows."""
    stmt = select(Document).where(Document.archived_at.is_(None))
    if like:
        stmt = stmt.where(or_(Document.title.ilike(like, escape=LIKE_ESCAPE), Document.content.ilike(like, escape=LIKE_ESCAPE)))
    return list(session.scalars(stmt.order_by(Document.updated_at.desc()).limit(limit)))


def shelved(session: Session, limit: int) -> list[Document]:
    """The shelved (archived) documents, most recently shelved first."""
    return list(session.scalars(
        select(Document).where(Document.archived_at.is_not(None)).order_by(Document.archived_at.desc()).limit(limit)
    ))


def count(session: Session) -> int:
    """How many documents there are."""
    return session.scalar(select(func.count(Document.id))) or 0


def count_unbinned(session: Session) -> int:
    """How many documents are not in the bin."""
    return session.scalar(select(func.count(Document.id)).where(Document.deleted_at.is_(None))) or 0

#: How the timeline pages documents: placed by when they were created, id as the tiebreak.
CREATED = (Document.created_at, Document.id)


def created_in(in_range: Callable):  # noqa: ANN201
    """The statement for live documents placed by creation, for the timeline's
    paged merge (`in_range` adds its window). An archived document is "kept, out
    of the way", the one thing a journal of what you were doing should not put
    back in front of you."""
    return in_range(select(Document).where(Document.archived_at.is_(None)), Document.created_at)


def created_days(session: Session, in_range: Callable) -> list[datetime]:
    """When each live document in the window was created, for the timeline's density."""
    return [created for (created,) in session.execute(
        in_range(select(Document.created_at).where(Document.archived_at.is_(None)), Document.created_at)
    ).all()]

# --- history ---------------------------------------------------------------------


def titled(session: Session, name: str, *, deleted: bool = False) -> list[Document]:
    """Non-private documents called `name` (casefolded), live or in the bin."""
    from tessellate.entry.bin import including_binned

    where = Document.deleted_at.is_not(None) if deleted else Document.deleted_at.is_(None)
    query = (
        select(Document)
        .where(where, Document.is_private.is_(False), Document.title.ilike(f"%{like_part(name)}%", escape=LIKE_ESCAPE))
        .order_by(Document.id)
    )
    with including_binned(session):
        rows = list(session.scalars(query))
    return [row for row in rows if (row.title or "").strip().lower() == name]


def writing(session: Session, like: str) -> list[Document]:
    """Every document that is neither binned nor private (shelved ones too) whose text matches."""
    return list(session.scalars(
        select(Document).where(
            Document.deleted_at.is_(None), Document.is_private.is_(False),
            Document.content.ilike(like, escape=LIKE_ESCAPE),
        ).order_by(Document.id)
    ))


def title_holding(session: Session, like: str) -> list[Document]:
    """Every document that is neither binned nor private whose title matches."""
    return list(session.scalars(
        select(Document).where(Document.deleted_at.is_(None), Document.is_private.is_(False), Document.title.ilike(like, escape=LIKE_ESCAPE)).order_by(Document.id)
    ))


def sealed(session: Session) -> list[Document]:
    """Private documents that are not in the bin."""
    return list(session.scalars(select(Document).where(Document.deleted_at.is_(None), Document.is_private.is_(True))))


def has_private(session: Session) -> bool:
    return session.scalar(select(Document.id).where(Document.is_private.is_(True)).limit(1)) is not None


#: A save that removes this much of the text is never folded away: at least
#: `CUT_CHARS`, and either half of the document or `CUT_ALWAYS`.
CUT_CHARS = 200
CUT_ALWAYS = 1000


def _cuts(old: str, new: str) -> bool:
    """Whether saving `new` over `old` throws away much of it.

    The smaller of two measures: the stretch between what both ends share
    (typing in one long paragraph is a tiny stretch) and the lines that are
    gone (two small edits far apart lose only their own lines).
    """
    low, high = 0, min(len(old), len(new))
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if old[low:mid] == new[low:mid] else (low, mid - 1)
    head, low, high = low, 0, min(len(old), len(new)) - low
    while low < high:
        mid = (low + high + 1) // 2
        same = old[len(old) - mid:] == new[len(new) - mid:]
        low, high = (mid, high) if same else (low, mid - 1)
    gone = len(old) - head - low
    if gone < CUT_CHARS:
        return False
    lines = Counter(old.splitlines()) - Counter(new.splitlines())
    gone = min(gone, sum(len(line) * count for line, count in lines.items()))
    return gone >= CUT_CHARS and (gone * 2 >= len(old) or gone >= CUT_ALWAYS)


#: How many unnamed versions a document keeps.
MAX_REVISIONS = 40


def record_revision(
    session: Session, document: Document, source: str, new_content: str, *, quiet_seconds: int, keep: int
) -> None:
    """Snapshot the document as it is *now*, before the caller writes `new_content`.

    **The history rule.** One row per sitting, holding the text from *before*
    it: saves within `quiet_seconds` of each other are one sitting and leave
    that row alone, however many there are. A sitting gets a further row only
    when the text now standing would otherwise be lost: a save that cuts much
    of it (`_cuts`), a change of hand (`source`), or an AI edit or a restore,
    each one act with a row of its own. At most `keep` unnamed rows stay, oldest dropped first; named versions are never dropped.

    Never raises: a history that fails to record must not fail the save.
    """
    if not (document.content or "").strip():
        return  # nothing to lose, and a Restore of it would blank the page
    try:
        latest = session.scalars(
            select(DocumentRevision).where(DocumentRevision.document_id == document.id)
            .order_by(DocumentRevision.id.desc()).limit(1)
        ).first()
        if latest is not None and not latest.name and source == latest.source == "edit":
            now = utcnow()
            #: Both made naive before comparing: SQLite reads back naive values,
            #: and a mixed comparison raises.
            idle = now.replace(tzinfo=None) - latest.created_at.replace(tzinfo=None)
            if idle.total_seconds() < quiet_seconds and not _cuts(document.content, new_content):
                latest.created_at = now  # the sitting goes on from this save
                return
        session.add(DocumentRevision(document_id=document.id, title=document.title, content=document.content, source=source))
        session.flush()
        stale = session.scalars(
            select(DocumentRevision)
            .where(DocumentRevision.document_id == document.id, or_(DocumentRevision.name.is_(None), DocumentRevision.name == ""))
            .order_by(DocumentRevision.id.desc()).offset(keep)
        ).all()
        for row in stale:
            session.delete(row)
    except Exception:  # noqa: BLE001 - a history must never block a save
        logger.debug("could not record a document revision", exc_info=True)


def revisions(session: Session, document_id: int) -> list[DocumentRevision]:
    """This document's history, newest first."""
    return list(session.scalars(
        select(DocumentRevision).where(DocumentRevision.document_id == document_id).order_by(DocumentRevision.id.desc())
    ))


def revision(session: Session, document_id: int, revision_id: int) -> DocumentRevision:
    row = session.get(DocumentRevision, revision_id)
    if row is None or row.document_id != document_id:
        raise NotFound(NO_REVISION)
    return row


def name_version(session: Session, document: Document, name: str) -> DocumentRevision:
    """A revision holding the document as it stands, which no later edit
    coalesces into."""
    row = DocumentRevision(
        document_id=document.id, title=document.title, content=document.content, source="edit", name=name
    )
    session.add(row)
    session.flush()
    return row


# --- the AI edit log ---------------------------------------------------------------


def log_ai_edit(
    session: Session, document_id: int, *, verb: str, instruction: str, excerpt: str,
    before: str, after: str, keep: int,
) -> DocumentAiEdit:
    """One accepted AI edit; the entries past `keep` newest are pruned, so a
    heavily edited document does not hold an unbounded pile of snapshots."""
    row = DocumentAiEdit(
        document_id=document_id, verb=verb, instruction=instruction, selection_excerpt=excerpt,
        before_content=before, after_content=after,
    )
    session.add(row)
    session.flush()
    ids = session.scalars(
        select(DocumentAiEdit.id).where(DocumentAiEdit.document_id == document_id).order_by(DocumentAiEdit.created_at.desc())
    ).all()
    stale = ids[keep:]
    if stale:
        session.execute(sa_delete(DocumentAiEdit).where(DocumentAiEdit.id.in_(stale)).execution_options(synchronize_session=False))
    return row


def ai_edits(session: Session, document_id: int) -> list[DocumentAiEdit]:
    """The changelog, newest first."""
    return list(session.scalars(
        select(DocumentAiEdit).where(DocumentAiEdit.document_id == document_id).order_by(DocumentAiEdit.created_at.desc())
    ))


# --- the Ask thread (L-documents-300) ---------------------------------------------


def ask_turns(session: Session, document_id: int) -> list[DocumentAskTurn]:
    """The thread, oldest first: the panel reads down and the newest is at the bottom."""
    return list(session.scalars(
        select(DocumentAskTurn).where(DocumentAskTurn.document_id == document_id).order_by(DocumentAskTurn.id)
    ))


def add_ask_turn(session: Session, document_id: int, question: str, answer: str, keep: int) -> DocumentAskTurn:
    """One exchange; the turns past the `keep` newest go, so a long thread is not an unbounded pile."""
    row = DocumentAskTurn(document_id=document_id, question=question, answer=answer)
    session.add(row)
    session.flush()
    ids = session.scalars(
        select(DocumentAskTurn.id).where(DocumentAskTurn.document_id == document_id).order_by(DocumentAskTurn.id.desc())
    ).all()
    if ids[keep:]:
        session.execute(sa_delete(DocumentAskTurn).where(DocumentAskTurn.id.in_(ids[keep:])).execution_options(synchronize_session=False))
    return row


def clear_ask_turns(session: Session, document_id: int) -> None:
    session.execute(sa_delete(DocumentAskTurn).where(DocumentAskTurn.document_id == document_id).execution_options(synchronize_session=False))


def replace_ask_turns(session: Session, document_id: int, pairs: list[tuple[str, str]]) -> None:
    """Put the thread back to `pairs` (what Undo and Redo of an ask or a Clear do)."""
    clear_ask_turns(session, document_id)
    for question, answer in pairs:
        session.add(DocumentAskTurn(document_id=document_id, question=question, answer=answer))
    session.flush()


def ai_edit(session: Session, document_id: int, entry_id: int) -> DocumentAiEdit:
    row = session.get(DocumentAiEdit, entry_id)
    if row is None or row.document_id != document_id:
        raise NotFound(NO_AI_EDIT)
    return row


def revert_ai_edit(session: Session, document: Document, entry: DocumentAiEdit) -> None:
    """Put the text from before `entry` back, and record the revert as an
    entry of its own, so the changelog stays a truthful record and a revert
    can itself be reverted."""
    session.add(DocumentAiEdit(
        document_id=document.id,
        verb="revert",
        instruction=f"Reverted: {entry.instruction}" if entry.instruction else "Reverted an AI edit",
        selection_excerpt=entry.selection_excerpt,
        before_content=document.content,
        after_content=entry.before_content,
    ))
    document.content = entry.before_content
    document.updated_at = utcnow()


def open_link_pairs(session: Session) -> list[tuple[int, int]]:
    """(document id, note id) for every attachment of a live, non-private
    document: what a graph `document:N` node is made of. A private document
    is sealed, so it never lends the map its notes."""
    query = (
        select(DocumentLink.document_id, DocumentLink.entry_id)
        .join(Document, Document.id == DocumentLink.document_id)
        .where(Document.archived_at.is_(None), Document.deleted_at.is_(None), Document.is_private == False)  # noqa: E712
    )
    return list(session.execute(query))


def link_fingerprint(session: Session) -> tuple:
    """What moves when a document is attached, detached, archived or edited:
    the graph's document layer keys its cache on it."""
    return (
        session.scalar(select(func.count(DocumentLink.id))) or 0,
        session.scalar(select(func.max(DocumentLink.created_at))),
        session.scalar(select(func.count(Document.id)).where(Document.archived_at.is_(None), Document.deleted_at.is_(None)))
        or 0,
        session.scalar(select(func.max(Document.updated_at))),
    )


def any_title(session: Session, document_id: int) -> str | None:
    """A document's title whatever its state, for a stop on a graph route."""
    row = session.get(Document, document_id)
    return row.title if row is not None else None


_MEDIA_ADDRESS = re.compile(r"\]\(/media/[^)\s]*")


def _picture_bytes(data_dir: Path, content: str) -> list[object]:
    """What each picture the words name holds: two uploads of one picture have two addresses. One that is not there is
    None; one sealed with no key at hand is like no other."""
    held: list[object] = []
    for address in re.findall(r"\]\((/media/[^\s)]+)", content):
        file = data_dir / "media" / Path(address).name
        try:
            held.append(hashlib.sha256(sealed_files.read(file)).digest() if file.is_file() else None)
        except sealed_files.SealedLocked:
            held.append(object())
    return held


def already_here(session: Session, data_dir: Path, title: str, content: str, shut: Callable[[Session, str], bool],
                 named: str = "") -> Document | None:
    """The oldest document of this space with these words: an import answers with it, no second copy (L-general-8512).

    Private documents, and those of a space `shut` says is private, are left out: their titles and words stay behind the lock.
    `named` is the type of a file that is its name as much as its words (`a.py`, `LICENSE`): only one of that name and type is it."""
    text = content.strip()
    if not text:
        return None
    pictured = "](/media/" in text
    query = select(Document).where(
        Document.deleted_at.is_(None), Document.is_private.is_(False),
        Document.title == title if pictured else func.trim(Document.content, " \t\r\n") == text,
    ).order_by(Document.id)
    if named:
        query = query.where(Document.title == title, Document.file_type == named)
    for other in session.scalars(query):
        if shut(session, other.workspace_id):
            continue
        if not pictured or (_MEDIA_ADDRESS.sub("](", other.content.strip()) == _MEDIA_ADDRESS.sub("](", text)
                            and _picture_bytes(data_dir, other.content) == _picture_bytes(data_dir, text)):
            return other
    return None
