"""Long-form documents (the editor tab): CRUD, export, and AI editing.

Documents are markdown, stored whole. They're deliberately not Entries, see
the model docstring: so they never appear in note search, the graph, or the
AI's retrieved context unless the user asks for them by name.
"""

from __future__ import annotations

import json
import logging
import re
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse

from tessellate.api import document_bundle, document_files, paging
from tessellate.api.chat_agent import stop_when_gone
from tessellate.api.downloads import attachment_headers
from tessellate.core.safe_filename import safe_filename
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from tessellate.api.edit_conflicts import refuse_if_stale
from tessellate.core.save_lock import one_save_at_a_time
from tessellate.core.content_hash import content_hash
from tessellate.ai import drafter, utilities, vision_ocr, writing_guides
from tessellate.core import activity, cited_sources, cjk, deps, docexport, docmeta, docthreads, docview, filetypes, runtable, syntaxcheck
from tessellate.core.config import user_now
from tessellate.core.database import (
    utcnow,
    like_escape,
)
from tessellate.api import bounds
from tessellate.core.deps import get_session
from tessellate.entry import by_address, holds, link_offers, manager_text, private_space
from tessellate.repo import uploads as uploads_repo
from tessellate.repo import content as content_repo
from tessellate.repo.content import DOCUMENTS, unshelved
from tessellate.repo import bookmarks as bookmark_repo
from tessellate.repo import goal_links, visible_notes
from tessellate.repo import documents as document_repo, library_meta
from tessellate.repo import study as study_repo
from tessellate.repo.documents import Document
from tessellate.entry.mentions import (
    BACKLINK_ROWS_MAX,
    BACKLINK_SOURCES_MAX,
    backlink_rows as _backlink_rows,
    backlink_spans as _backlink_spans,
)
from tessellate.entry.manager import entries_for_document, get_entry, link_document, log_action, unlink_document
from tessellate.entry.manager_text import join_blocks, readable_embeds, strip_inline_markdown
from tessellate.entry.properties import strip as strip_properties

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

# A generous cap: this is long-form writing, but an unbounded column is how a
# runaway paste takes the database with it. A code file has its own, larger one
# (`filetypes.max_chars`, L-documents-291); the fields below take the larger of
# the two as a ceiling and `_within_limit` applies the one the type names.
MAX_CODE_CONTENT = filetypes.MAX_CODE_CHARS


def _within_limit(file_type: str | None, content: str | None) -> None:
    """Refuse a text over its type's cap, in the one 422 shape every too-long field has (so the message names the right limit)."""
    limit = filetypes.max_chars(file_type)
    if content is not None and len(content) > limit:
        raise RequestValidationError([{"type": "string_too_long", "loc": ("body", "content"), "msg": "", "input": "", "ctx": {"max_length": limit}}])

#: The AI-edit changelog (DocumentAiEdit) is a per-document log, not a
#: process-lifetime ring buffer like taskhistory.py's: it has to survive a
#: restart: but it still needs a ceiling, or a document rewritten by the AI
#: hundreds of times over its life would keep every full before/after
#: snapshot forever. Oldest entries are pruned past this on each new write.
MAX_AI_EDIT_LOG_PER_DOCUMENT = 20
#: How much of the targeted passage a changelog entry shows, enough to say
#: what it touched, not the whole thing (that's what reverting is for).
SELECTION_EXCERPT_CHARS = 160


class DocumentBody(bounds.NulFree):
    title: str = Field(default="Untitled", min_length=1, max_length=200)
    content: str = Field(default="", max_length=MAX_CODE_CONTENT)
    #: A bare extension ("md", "py"), a dotted one or a filename. An unknown
    #: type is refused, 422 naming the valid ones: it used to become markdown
    #: unseen, so `exe` and `../../etc` were stored as `md` (audit 1031 DC8).
    file_type: str = Field(default=filetypes.DEFAULT_FILE_TYPE, max_length=40)
    #: Made as a sub-page of this document (D14, `/subpage` and the kebab's New sub-page).
    parent_id: int | None = None
    from_note_id: int | None = None  #: expanded from: a private note is refused
    from_file: str | None = Field(default=None, max_length=2000)  #: text read from this picture or file
    imported: bool = False  #: a file converted in the browser: say when it is already here

    @field_validator("file_type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        return filetypes.require(value)


class DocumentPatch(bounds.NulFree):
    title: bounds.name_of(200) | None = None
    content: str | None = Field(default=None, max_length=MAX_CODE_CONTENT)
    #: None means "leave it alone", the same convention as the two fields
    #: above, so an autosave sending only `content` cannot reset a
    #: document's type back to markdown.
    file_type: str | None = Field(default=None, max_length=40)
    #: Take an archived document off the shelf with this edit; without it an
    #: archived document refuses the PUT (409), as a binned note does.
    unarchive: bool = False
    #: Who is making this change, for the history: "edit" (a person typing),
    #: "ai" (an accepted suggestion), "restore" (rolling back). The frontend
    #: says so because only it knows, by the time a PATCH arrives the text
    #: looks the same whoever wrote it.
    revision_source: Literal["edit", "ai", "restore", "conflict"] = "edit"
    #: The `content_hash` of the text this edit started from: a save over
    #: text another window has since changed is refused with 409 rather than
    #: silently overwriting it (api/edit_conflicts.py). None is unchecked.
    base_hash: str | None = Field(default=None, max_length=64)
    #: The comment threads (core/docthreads.py). None leaves them alone, like
    #: the fields above, so an autosave that sends only text cannot wipe them;
    #: a list, even an empty one, replaces them.
    threads: list[dict] | None = None
    #: `threads_hash` of the list this edit started from, so a save over
    #: threads another window has since changed is refused with 409 as text is.
    base_threads_hash: str | None = Field(default=None, max_length=64)
    #: Move under this document (D14); null is the top level. Only when the
    #: body names it (`model_fields_set`): an autosave never moves a page.
    parent_id: int | None = None

    @field_validator("file_type")
    @classmethod
    def _known_type(cls, value: str | None) -> str | None:
        return None if value is None else filetypes.require(value)


class AiEditBody(BaseModel):
    """Ask the AI to rewrite, write, or remove, the document editor's AI
    panel reskinned from a single rewrite action into a small general
    assistant, asked for directly. `verb` picks which of the three the
    instruction is asking for; `instruction` is validated against it below
    rather than at the field level, since "remove this" needs no words at
    all when a selection already says what to remove.
    """

    instruction: str = Field(default="", max_length=500)
    # When set: "edit"/"remove" rewrite or strip from just this passage;
    # "write" inserts new text directly after it. Empty means "the whole
    # document" for edit/remove, or "at the end" for write.
    selection: str = Field(default="", max_length=MAX_CODE_CONTENT)
    #: "edit" (default, unchanged): rewrite the target to the instruction.
    #: "write": generate a new passage and insert it, the target is
    #: context, not something to overwrite. "remove": delete what the
    #: instruction (or the selection alone) describes, leaving everything
    #: else exactly as written.
    verb: Literal["edit", "write", "remove"] = "edit"
    guides: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=3)  # writing guides by name (L-chat-842)


#: How much of a document's opening the list view gets. Long enough for three
#: lines at the card's width, short enough that listing 200 documents does not
#: ship 200 whole documents to draw a list, which is the reason `_summary`
#: withholds `content` in the first place.
PREVIEW_CHARS = 240


#: `:-:` is an alignment cell too (one dash), and `---` on its own line is a rule.
_TABLE_RULE = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
_HORIZONTAL_RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
#: What is left of a line's syntax once its marker is off (DX27, audit 1102): an
#: ordered number, a task box, a callout head, and `==highlight==`.
_LEAD_ORDERED = re.compile(r"^\d{1,9}[.)]\s+")
_LEAD_TASK = re.compile(r"^\[[ xX]\]\s+")
_CALLOUT_HEAD = re.compile(r"^\[![\w-]+\][+-]?\s*")
_HIGHLIGHT = re.compile(r"==([^=\n]+)==")


def _preview_line(line: str) -> str:
    """One line as plain words: a table row becomes its cells ("REM, 25%"), the
    `| --- |` rule under its header nothing, and bold, links and code lose
    their markers; a `[[link]]` shows the words it draws. dog3-1026 D7: the list card showed raw `| Stage | Share |`."""
    if line.startswith("|") and line.endswith("|"):
        if _TABLE_RULE.match(line):
            return ""
        line = ", ".join(cell.strip() for cell in line.strip("|").split("|") if cell.strip())
    if _HORIZONTAL_RULE.match(line):
        return ""
    line = strip_inline_markdown(_HIGHLIGHT.sub(r"\1", manager_text.wiki_plain(readable_embeds(line)))).lstrip("#>-*+ \t")
    return _CALLOUT_HEAD.sub("", _LEAD_TASK.sub("", _LEAD_ORDERED.sub("", line)))


def _preview(content: str) -> str:
    """The opening of a document, flattened to one run of prose.

    The Library's document list showed a title, a word count and a date and
    nothing else, so telling four similarly-named drafts apart meant opening
    each one. Reported as the Documents sub-tab being "boring" and wanting
    previews.

    Markdown structure is stripped rather than rendered: a preview that begins
    with `# ` or `- ` spends its first characters on syntax, and a heading is
    usually a restatement of the title that is already on the card. Blank
    lines collapse for the same reason, three lines of preview should be
    three lines of the document's words.
    """
    # Leading markdown syntax only, a `#` inside a sentence stays. The blocks
    # stay apart (`join_blocks`, INBOX 464): a heading is not the first word
    # of the sentence under it.
    text = join_blocks(docexport.without_comments(strip_properties(content)), strip=_preview_line, limit=PREVIEW_CHARS)
    if len(text) <= PREVIEW_CHARS:
        return text
    # Cut at a word boundary, not mid-word. A hard slice ended the first
    # rendered preview on "a different kind of de", which reads as the text
    # being broken rather than as there being more of it. The ellipsis is what
    # says "there is more"; without it a clean cut just looks like a document
    # that stops.
    cut = text[:PREVIEW_CHARS]
    space = cut.rfind(" ")
    if space > PREVIEW_CHARS // 2:
        cut = cut[:space]
    return cut.rstrip(" ,;:-") + "\u2026"


#: The first picture a document embeds from the app's own uploads, as `![alt](/media/name.ext)`; the options ride in the alt text.
#: Only the path is a pattern, matched at a fixed place: an alt pattern searched from every "![" rescans the rest of the
#: line from each one, quadratic on a run of "![" (CodeQL 2305), so `_cover` finds the "](" end first and looks back.
_COVER_PATH = re.compile(r"/media/[A-Za-z0-9._-]{1,200}(?=[ )])")


def _cover(content: str) -> str:
    """The page card's cover (L-documents-80): taken from the content the summary already holds, so the list pays no request per row.

    Each look-back stops at the previous "]" or line end, and the "](" before it is one, so every scan covers a span
    no other scan covers: linear in the content however it repeats.
    """
    content = content or ""
    end, before = content.find("](/media/"), 0
    while end != -1:
        stop = max(content.rfind("]", before, end), content.rfind("\n", before, end))
        start = content.find("![", stop + 1, end)
        path = _COVER_PATH.match(content, end + 2) if start != -1 else None
        if path:
            return path.group(0)
        end, before = content.find("](/media/", end + 1), end
    return ""


def _summary(document: Document, sketches: frozenset[str] | set[str] = frozenset()) -> dict:
    #: A code file's card shows its first lines as written (L-documents-165).
    preview = filetypes.code_preview(document.content, PREVIEW_CHARS) if filetypes.is_code(document.file_type) else _preview(document.content)
    return {
        "id": document.id,
        "title": document.title,
        "updated_at": document.updated_at.isoformat(),
        "words": cjk.prose_word_count(document.content),
        #: What describes a code file better than its words (1031 CE8: "19
        #: words just now" for a script); the card says lines and type.
        #: A last newline ends a line, it does not start one: the status bar counts this way, so the two agree.
        "lines": filetypes.code_lines(document.content),
        "preview": preview,
        "cover": _cover(document.content),
        #: "A table", "2 pictures": what a row with no words of its own says instead (entry/holds.py).
        **holds.of_document(document, preview, sketches),
        # Normalised on the way out as well as in: a row written before this
        # column existed, or by a restore from an older backup, can hold
        # anything at all, and the editor picks its whole mode from this.
        "file_type": filetypes.normalise(document.file_type),
        "archived_at": document.archived_at.isoformat() if document.archived_at else None,
        #: The Library draws the tree from this (D14); null is the top level.
        "parent_id": document.parent_id,
        #: A kept copy of a private document's unsaved words is never left readable behind the lock (L-documents-179).
        "is_private": bool(document.is_private),
        # The frontmatter's keys and values, so the Library can filter on a
        # property without a request per document (DOCUMENTS_PLAN Phase 3 item
        # 4's second clause). It rides on the summary rather than on `_full`
        # because the list is the only place that needs it: the editor has the
        # content and parses its own. See `core/docmeta.py` for why the parse
        # is here at all rather than in the browser.
        "properties": docmeta.properties(document.content or ""),
    }


def _full(document: Document, session: Session | None = None) -> dict:
    body = {
        **_summary(document),
        #: The day it was made, beside the day it was last saved: a peek says both (the owner, 2026-12-13).
        "created_at": document.created_at.isoformat() if document.created_at else None,
        "content": document.content,
        "content_hash": content_hash(document.content),
        "threads": docthreads.load(document.threads),
        "threads_hash": content_hash(document.threads),
    }
    if session is not None:
        body["notes"] = _linked_notes(session, document.id)
        #: The breadcrumb in the document head, root first (D14).
        #: A public sub-page under a private parent names it by the label, never its title (review of PR 222).
        body["parents"] = [{"id": p.id, "title": p.title if document.is_private else private_space.visible_title(session, p)}
                           for p in document_repo.parents(session, document)]
    return body


def _parent_or_refuse(session: Session, document_id: int | None, parent_id: int | None) -> int | None:
    """The parent a create or a move names, checked: it exists, is not in the
    bin, and is not the document or one of its own sub-pages."""
    if parent_id is None:
        return None
    DOCUMENTS.writable(session, parent_id)
    if document_id is not None and document_repo.would_cycle(session, document_id, parent_id):
        #: Said when a move would make a loop (D14): the person's words, not the graph's.
        raise HTTPException(status_code=409, detail="A page cannot go under itself or one of its own sub-pages.")
    return parent_id


def _linked_notes(session: Session, document_id: int) -> list[dict]:
    """The notes attached to this document, as previews.

    A note and a document are different things on purpose, but they are
    usually about the same thing, asked for directly: "the documents and
    notes sections and features need to be more integrated together".
    """
    from tessellate.entry.manager_text import readable_content

    return [
        {
            "id": entry.id,
            "preview": readable_content(entry)[:120],
            "is_private": bool(entry.is_private),
        }
        for entry in entries_for_document(session, document_id)
    ]


def _existing(session: Session, document_id: int) -> Document:
    return document_repo.get(session, document_id)


class AttachBookmarkBody(BaseModel):
    bookmark_id: int


@router.get("/{document_id}/bookmarks")
def document_bookmarks(document_id: int, session: Session = Depends(get_session)) -> list[dict]:
    """Bookmarks attached to this document, same References concept as a
    note's own `/entries/{id}/bookmarks` (asked about directly: "should
    bookmarks show in documents... as well?")."""
    _existing(session, document_id)
    rows = bookmark_repo.attached_to_document(session, document_id)
    return [
        {"id": b.id, "url": b.url, "title": b.title, "group_name": b.group_name}
        for b in rows
    ]


@router.post("/{document_id}/bookmarks", status_code=201)
def attach_bookmark(
    document_id: int, body: AttachBookmarkBody, session: Session = Depends(get_session)
) -> dict:
    DOCUMENTS.writable(session, document_id)
    if bookmark_repo.attach_to_document(session, document_id, body.bookmark_id):
        session.commit()
    return {"attached": True}


@router.delete("/{document_id}/bookmarks/{bookmark_id}")
def detach_bookmark(
    document_id: int, bookmark_id: int, session: Session = Depends(get_session)
) -> dict:
    DOCUMENTS.writable(session, document_id)
    bookmark_repo.detach_from_document(session, document_id, bookmark_id)
    session.commit()
    return {"detached": True}


def _process_committed_media(session: Session, content: str) -> None:
    """Trigger OCR/captioning/vision-OCR for every `/media/…` upload this
    document's content references: see core/media_process.py's own
    docstring for why this fires on save rather than on upload."""
    from tessellate.core import media_process

    media_process.process_referenced_uploads(
        session, deps.get_config().data_dir / "media", content
    )


@router.get("/file-types")
def list_file_types() -> dict:
    """Every selectable document type, with what the editor needs to behave
    like one.

    Served rather than duplicated into `app.js` because indenting and
    comment-toggling happen on keystrokes and cannot wait for a round trip, 
    so the frontend needs the table itself, not a lookup endpoint. One copy,
    fetched once; two copies would be two things to update, and the failure
    mode of them disagreeing is Ctrl+/ writing the wrong comment marker into
    someone's file.

    Declared **above** `/{document_id}` deliberately: FastAPI matches routes in
    definition order, and "file-types" is a perfectly good string for a path
    parameter typed `int`, registered the other way round this would 422 on
    every call instead of answering.
    """
    return {"default": filetypes.DEFAULT_FILE_TYPE, "types": filetypes.as_dicts(), "run_summary": runtable.summary(),
            "code_max_chars": filetypes.MAX_CODE_CHARS}


class SyntaxCheckBody(BaseModel):
    language: str = Field(min_length=1, max_length=16)
    text: str = Field(default="", max_length=syntaxcheck.MAX_CHARS)


@router.post("/check-syntax")
def check_syntax(body: SyntaxCheckBody) -> list[dict]:
    """Syntax diagnostics for a code document (INBOX 392).

    `[{line, col, message, severity}]`, 1-based, empty when the text parses.
    Stateless on purpose: it takes the text rather than a document id, so the
    editor can check what is on screen before it has been saved, and it never
    touches the database. A language this server cannot check is a 400, not
    an empty list, because an empty list is what "no errors" looks like.
    Declared above `/{document_id}` for the reason `/file-types` is.
    """
    try:
        return syntaxcheck.check(body.language, body.text)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


class LinkOffersBody(BaseModel):
    text: str = Field(default="", max_length=link_offers.TEXT_MAX)
    #: The document being written: its own title is not a name to link to.
    document_id: int | None = None


@router.post("/link-offers")
def document_link_offers(body: LinkOffersBody, session: Session = Depends(get_session)) -> dict:
    """Where the text names another note or document (VC5): `{offers: [{start,
    end, text, kind, name, link}]}`, the first mention of each, in text order.

    Stateless like `/check-syntax`: it takes the text on screen rather than a
    saved document, and writes nothing. Declared above `/{document_id}`.
    """
    own = document_repo.find(session, body.document_id) if body.document_id else None
    return {"offers": link_offers.offers(session, body.text, exclude_title=own.title if own else None)}


#: A page of the document list, not a ceiling on how many documents a
#: notebook may hold: a caller that wants all of them pages until
#: `X-Total-Count` is satisfied (`loadDocuments` in documents.js,
#: `renderLibraryDocuments` in library.js), exactly the way `GET /entries`
#: is read. 200 because that is the number `GET /conversations` already
#: caps at, and because every surface built on this response draws far
#: fewer than that at once: the Documents sidebar shows eight
#: (`RECENT_DOCS_SHOWN`), the Library's own pager offers 24 or 48. At the
#: measured row cost (about 400 bytes of summary, never the document's
#: text) a page is about 78 KB instead of a response that grows with the
#: table forever.
DOCUMENTS_PAGE_SIZE = 200
DOCUMENTS_PAGE_SIZE_MAX = 1000


@router.get("")
def list_documents(
    response: Response,
    q: bounds.SearchWords = Query(default=""),
    limit: int = Query(default=DOCUMENTS_PAGE_SIZE, ge=1, le=DOCUMENTS_PAGE_SIZE_MAX),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> list[dict]:
    """A page of documents, newest-first, optionally narrowed by `q`.

    **Paged, with an offset, which is the whole point.** This list was
    genuinely unbounded until now, and carried the reasoning that "an
    unbounded read is the same cost `GET /entries` already pays on every
    load". That premise stopped being true when `/entries` was capped: this
    was mirroring a sibling that had moved. Measured at 300 documents, one
    response was 300 rows and 116.7 KB and grew with the table with nothing
    to stop it.

    What the old comment was right about is the failure it was avoiding: a
    silent cap with *no* offset makes everything past it permanently
    unreachable. So the cap comes with `limit`, `offset` and an
    `X-Total-Count` header giving the real size of the current selection
    (with `q` applied, when `q` is given), and both frontends that need the
    whole list ask for the next page until they have it. Nothing that could
    be reached before is unreachable now; only the size of one response is
    bounded.

    `q`, when given, is the gap that client-side filtering can't close on
    its own: `_summary()` never sends document *content* to the browser (a
    document can run to thousands of words, unlike a note), so there was no
    way to search what a document actually says, only its title, despite
    the AI already being able to (`ai/tools/documents.py`'s `_list_documents`
    has searched title *and* content this way since it was written; this
    mirrors that filter rather than inventing a second one). Plain
    case-insensitive substring matching, not semantic search, whether
    documents get embeddings at all is a separate, larger decision.
    """
    offset = paging.start(cursor, offset)
    # Archived documents are kept, but out of the way, reachable via the
    # Library's Shelved filter (routes_library._shelved), not this list.
    term = q.strip()
    since = until = None
    #: **A window in the search is a window** (CHAT_PLAN section 2, the
    #: documents row): "harbor last week" is the documents about the harbor
    #: edited in the last week, read by the notes search's own reader
    #: (`search.query.understand`, through the one recogniser), so a phrase
    #: means one stretch of days in every search box.
    if term:
        from tessellate.search import query as search_query

        understood = search_query.understand(term, user_now(deps.get_config()))
        if understood.since is not None:
            since = datetime.combine(understood.since, time.min)
            if understood.until is not None:
                until = datetime.combine(understood.until + timedelta(days=1), time.min)
            term = understood.subject if not understood.time_only else ""
    # Counted over the same filters as the page, never over the whole table:
    # with `q` given, "how many are there" means how many match, or a caller
    # paging a search would loop past the end of its own results.
    rows, total = document_repo.page(session, term=term, since=since, until=until, limit=limit, offset=offset)
    response.headers["X-Total-Count"] = str(total)
    paging.finish(response, offset, limit, total)
    #: A saved set from a note now private shows none of its questions, and a search cannot probe them.
    held = study_repo.held_ids(session, {d.id for d in rows})
    rows = [d for d in rows if not (term and d.id in held)]
    filed = library_meta.shown(session, rows)
    sketches = uploads_repo.sketches_shown(session, (d.content or "" for d in rows))
    return [_summary(d, sketches) | docmeta.with_filed(d.content or "", filed[d.id]) | ({"preview": ""} if d.id in held else {}) for d in rows]


#: How many documents and how many headings per document the Library's
#: Contents index reads. An index of a notebook is for finding your place; a
#: document with four hundred headings is a book, and its outline is in the
#: editor.
OUTLINE_DOCUMENTS = 500
OUTLINE_HEADINGS = 40


def _document_headings(content: str) -> list[dict]:
    """`{line, level, text}` for each markdown heading, `line` zero-based (the
    editor's `jumpToDocLine` takes that): `utilities.outline`, the one
    outline the editor, this index and the agent share."""
    return utilities.outline(content, limit=OUTLINE_HEADINGS)


@router.get("/outline")
def documents_outline(session: Session = Depends(get_session)) -> list[dict]:
    """Every live document with its headings, for the Library's Contents index
    (INBOX 445 (1)): categories hold notes, and documents hold sections.

    One request rather than one `GET /documents/{id}` per document, because the
    list deliberately never carries content (`_summary`); the headings are the
    only part of it this index needs, so only they are sent. Markdown only: a
    code file's "headings" are comments.
    """
    rows = document_repo.live(session, limit=OUTLINE_DOCUMENTS)
    out = []
    for document in rows:
        kind = filetypes.get(document.file_type)
        out.append(
            {
                "id": document.id,
                "title": document.title,
                "created_at": document.created_at.isoformat(),
                "updated_at": document.updated_at.isoformat(),
                "file_type": kind.ext,
                "headings": _document_headings(document.content) if kind.previewable else [],
            }
        )
    return out


#: The most source lines `GET /documents/sources` answers with; `more` says some were left out.
SOURCES_MAX = 2000


@router.get("/sources")
def documents_sources(session: Session = Depends(get_session)) -> dict:
    """The sources every live document defines, newest document first, for the sources manager.

    The documents are the ones the other lists read (`document_repo.live`), less
    a saved set that may not be shown while a note is private.
    """
    rows = document_repo.live(session, limit=CONTENTS_READ_MAX)
    held = study_repo.held_ids(session, {d.id for d in rows})
    found = [
        {"document_id": d.id, "title": d.title, **source}
        for d in rows
        if d.id not in held
        for source in cited_sources.sources_in(d.content or "")
    ]
    return {"sources": found[:SOURCES_MAX], "more": len(found) > SOURCES_MAX or len(rows) >= CONTENTS_READ_MAX}


@router.post("", status_code=201)
def create_document(
    body: DocumentBody, session: Session = Depends(get_session)
) -> dict:
    parent_id = _parent_or_refuse(session, None, body.parent_id)
    _within_limit(body.file_type, body.content)
    title = body.title.strip() or "Untitled"
    if body.imported and (here := document_repo.already_here(session, deps.get_config().data_dir, title, body.content, private_space.is_private_space)):
        return _kept(session, here)
    document = document_repo.create(
        session,
        title=title,
        content=body.content, from_note_id=body.from_note_id, from_file=body.from_file,
        file_type=filetypes.normalise(body.file_type),
    )
    document.parent_id = parent_id
    log_action(session, "created", "document", document.id, private_space.audit_title(session, document))
    session.commit()
    _process_committed_media(session, document.content)
    return {**_full(document, session), "already_here": None}


#: Same ceiling as every other upload in the app (routes_files.MAX_FILE_BYTES).
#: Kept as its own name rather than imported, because these two limits answer
#: different questions: how big a picture may be, and how big a document may
#: be: and a future change to one should not silently move the other.
MAX_IMPORT_BYTES = bounds.FILE_TEXT_MAX


class ContentItem(BaseModel):
    id: int
    content: str = Field(max_length=MAX_CODE_CONTENT)
    #: The `content_hash` of the text this item was worked out from (audit
    #: 1028 D11): an undo of a replace wrote the old text back over any edit
    #: made since. One stale item refuses the batch, which lands whole.
    base_hash: str | None = Field(default=None, max_length=64)


class ContentBatch(BaseModel):
    documents: list[ContentItem] = Field(max_length=1000)


#: The most documents `GET /contents` reads, the same bound the write takes.
CONTENTS_READ_MAX = 1000


@router.get("/contents")
def read_contents(
    file_type: str | None = Query(default=None, max_length=40),
    session: Session = Depends(get_session),
) -> list[dict]:
    """Every live document's id, title and text in one response, for Replace
    in every document's scan (OPEN row 1055). It read `GET ""` (one page)
    and then each document by its own request, so past the first page it
    missed documents, and at fifty it cost fifty-one requests. The pattern is
    matched in the browser because it may be a regular expression.
    `file_type` narrows it to one kind: a SQL run reads the CSV documents
    its query names as tables (OPEN row 1069)."""
    rows = document_repo.live(
        session, limit=CONTENTS_READ_MAX, file_type=filetypes.normalise(file_type) if file_type else None
    )
    return [
        {
            "id": d.id, "title": d.title, "file_type": filetypes.normalise(d.file_type),
            "content": d.content or "", "content_hash": content_hash(d.content),
        }
        for d in rows
    ]


@router.post("/contents")
def write_contents(body: ContentBatch, session: Session = Depends(get_session)) -> dict:
    """Many documents' text in one transaction (DOCUMENTS 24 row 9): Replace in
    every document writes its results here, and its one undo step writes the
    originals back the same way, so a replace over fifty documents lands, or
    is taken back, whole. Every id is checked before anything is written; each
    changed document keeps the version it replaced in its history."""
    ids = [item.id for item in body.documents]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="A document is listed twice.")
    documents = {doc.id: doc for doc in (DOCUMENTS.writable(session, doc_id) for doc_id in ids)}
    _refuse_unwritable(body.documents, documents)
    for item in body.documents:
        _within_limit(documents[item.id].file_type, item.content)
    updated = []
    for item in body.documents:
        document = documents[item.id]
        if item.content == document.content:
            continue
        _record_document_revision(session, document, item.content)
        document.content = item.content
        document.updated_at = utcnow()
        updated.append(document.id)
    if updated:
        log_action(session, "edited", "document", updated[0], f"{len(updated)} documents in one replace")
    session.commit()
    #: The hook a save runs (audit 1028 D13): a replace that adds a picture
    #: reference is a committed save of it.
    for doc_id in updated:
        _process_committed_media(session, documents[doc_id].content)
    return {"updated": updated, "hashes": {str(doc_id): content_hash(doc.content) for doc_id, doc in documents.items()}}


def _refuse_unwritable(items: list[ContentItem], documents: dict[int, Document]) -> None:
    """Nothing is written when one item cannot be: an archived document is
    read-only until it is restored, and a stale `base_hash` means the text
    changed after the batch was worked out."""
    if any(doc.archived_at for doc in documents.values()):
        raise HTTPException(status_code=409, detail="An archived document can't be changed. Restore it first.")
    stale = [
        item.id for item in items
        if item.base_hash and item.content != documents[item.id].content
        and content_hash(documents[item.id].content) != item.base_hash
    ]
    if stale:
        raise HTTPException(
            status_code=409,
            detail=f"{len(stale)} of these documents changed since, so nothing was written.",
        )


#: A bundle's pictures are stored afresh on each import, so their addresses are not part of "the same".
def _kept(session: Session, document: Document) -> dict:
    return {**_full(document, session), "already_here": {"id": document.id, "title": document.title}}


def _check_saveable(title: str, content: str) -> None:
    """The limits saving a document holds: its length, and no NUL (`DocumentBody`)."""
    _within_limit("md", content)
    try:
        DocumentBody(title=title, content=content)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_url=False, include_input=False, include_context=False)) from exc


class _AlreadyHere(Exception):
    """Leaves `document_bundle.opened` by its failure path."""


def _import_bundle(session: Session, file: UploadFile, name: str) -> dict:
    """The document's own zip with its pictures, back as a document (`document_bundle`)."""
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"That file is larger than {MAX_IMPORT_BYTES // (1024 * 1024)} MB.")
    here = None
    try:
        with document_bundle.opened(data, name, session, MAX_IMPORT_BYTES, _check_saveable) as (title, content):
            if here := document_repo.already_here(session, deps.get_config().data_dir, title, content, private_space.is_private_space):
                raise _AlreadyHere  # inside the block, so the pictures just stored are taken back
            document = document_repo.create(session, title=title, content=content, file_type="md")
            log_action(session, "imported", "document", document.id, private_space.audit_title(session, document))
            session.commit()
    except _AlreadyHere:
        session.refresh(here)
        return {**_kept(session, here), "truncated": False, "encoding_note": "", "kept_chars": len(here.content)}
    _process_committed_media(session, document.content)
    return {**_full(document, session), "truncated": False, "encoding_note": "", "kept_chars": len(content),
            "already_here": None}


def _said_of_import(viewed: docview.ViewedFile, suffix: str) -> dict:
    """What the person is told about how the file was read."""
    return {
        "truncated": viewed.truncated,
        "encoding_note": "Read as Windows-1252, as older Windows apps save text. Check the accents."
        if viewed.encoding == "windows-1252" else "",
        "kept_chars": docview.MAX_VIEW_CHARS if viewed.source == "converted" else docview.view_limit(suffix),
    }


@router.post("/import", status_code=201)
def import_document(
    file: UploadFile, session: Session = Depends(get_session)
) -> dict:
    """Turn an uploaded file into a document.

    Asked for directly: the chat's attach button should take *any* file, with
    "images … in the image gallery (any image format), and the others should
    probably go in the documents subtab". This is the second half, images
    already had a home (`POST /media/upload`), and everything else had none.

    What arrives is a .docx, .pdf, .csv, .md, a source file; what is stored is
    its **text**, extracted by `core/docview.py`, in an ordinary Document row.
    That is deliberate and is the same decision the file viewer made: this app
    never serves an uploaded byte back inline, so importing means converting
    once, on the way in, rather than keeping a binary the rest of the app would
    have to learn to handle.

    Declared above `/{document_id}` because FastAPI matches in declaration
    order and "import" is not an int, the same trap `/file-types` sits above.
    """
    name = (file.filename or "file").strip() or "file"
    suffix = docview.effective_suffix(name)
    if suffix == ".zip":
        return _import_bundle(session, file, name)
    stage_as = document_files.import_suffix(file, suffix)

    # Written to a scratch file rather than held in memory: docview reads a
    # path (so does every extractor behind it), and a 50 MB upload buffered
    # whole is 50 MB of this process for as long as the request runs.
    with tempfile.TemporaryDirectory(prefix="mm-import-") as scratch:
        staged = Path(scratch) / f"upload{stage_as}"
        size = 0
        with staged.open("wb") as out:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_IMPORT_BYTES:
                    raise HTTPException(
                        status_code=413, detail=f"That file is larger than {MAX_IMPORT_BYTES // (1024 * 1024)} MB."
                    )
                out.write(chunk)
        # The scanned-PDF fallback, same as the file viewer's. Importing a
        # scan and importing a text PDF must not need different actions from
        # the user: this is the "hands off" half, and the models and the
        # rasteriser it needs are the "optionally customisable" half. Costs
        # nothing for every other file type: `docview` only consults a reader
        # once a PDF has turned out to have no text layer.
        #: Listed while it reads (OPEN 1095, the activity contract's rule 5):
        #: a 50 MB PDF or a scan read by the vision model takes a while.
        with activity.track("import", f"Importing {name[:80]}", stoppable=False):
            viewed = docview.extract(staged, vision_reader=vision_ocr.pdf_reader_or_none())
            #: A reviewed Word file is read by our own reader, which leaves pictures out of a view.
            pictures = []
            if stage_as == ".docx" and docview.docx_has_revisions(staged):
                words, pictures = docview.docx_with_pictures(staged)

    #: **A saved web page becomes prose here, and only here** (Phase 7).
    #: `docview.extract` hands back an .html file's own markup, because the
    #: viewer's preview pane serves exactly that inside a sandboxed response
    #: and converting inside the extractor turned that pane into a page
    #: showing `# Hi`. An *import* wants the opposite: this is a document from
    #: now on, and a document of tags is not one anybody can edit.
    if suffix in docview.HTML_SUFFIXES and viewed.text.strip():
        #: The page is source to the viewer (the code limit) but prose once converted: kept to the prose view.
        converted, cut = docview._clip(docview.html_to_markdown(viewed.text))  # noqa: SLF001
        viewed = docview.ViewedFile(text=converted, kind="markdown", source="converted", truncated=viewed.truncated or cut, encoding=viewed.encoding)

    if not viewed.text.strip():
        # The extractor's own message says *why*, a scan with no text layer
        # reads differently from a converter that is not installed, and it is
        # a better error than anything this route could invent.
        raise HTTPException(
            status_code=422,
            detail=viewed.message or "There was no readable text in that file.",
        )

    title = document_files.import_title(name, suffix, viewed)
    said = _said_of_import(viewed, suffix)
    if pictures:
        #: Stored uncommitted: a file already here rolls them back, bytes and all.
        text, cut = docview._clip(document_files.with_pictures(session, words, pictures))  # noqa: SLF001
        viewed = docview.ViewedFile(text=text, kind=viewed.kind, source=viewed.source, truncated=cut, encoding=viewed.encoding)
    if here := document_repo.already_here(session, deps.get_config().data_dir, title, viewed.text, private_space.is_private_space):
        session.rollback()
        return {**_kept(session, here), **said}
    document = document_repo.create(
        session,
        title=title,
        content=viewed.text,
        # The extracted text is markdown-ish prose whatever it came from, so
        # it opens in the editor that suits it. A code file keeps its own type
        # so the gutter and comment toggle work on it.
        #
        #: And a *converted* file is markdown now whatever its name was: a
        #: saved web page comes out of `docview` as markdown (Phase 7), and
        #: stored as "html" it would open in the editor as HTML source with
        #: every markdown feature off, which is the file's old shape being
        #: described rather than its new one.
        file_type=(
            "md"
            if viewed.kind == "markdown" and viewed.source == "converted"
            else document_files.import_type(suffix)
        ),
    )
    log_action(session, "imported", "document", document.id, private_space.audit_title(session, document))
    session.commit()
    if pictures:
        _process_committed_media(session, document.content)
    return {
        **_full(document, session),
        "already_here": None,
        **said,
    }


@router.get("/{document_id}")
def get_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    return _full(_existing(session, document_id), session)


@router.put("/{document_id}")
def update_document(
    document_id: int, body: DocumentPatch, session: Session = Depends(get_session)
) -> dict:
    """Save a document, one save at a time (L-general-119): the check and the write run under its lock."""
    with one_save_at_a_time("document", document_id):
        return _save_document(document_id, body, session)


def _save_document(document_id: int, body: DocumentPatch, session: Session) -> dict:
    document = unshelved(DOCUMENTS.writable(session, document_id), unarchive=body.unarchive)
    _within_limit(body.file_type or document.file_type, body.content)
    if body.threads is not None and docthreads.too_large(body.threads):
        raise HTTPException(
            status_code=422,
            detail="This document has too many comments and replies to keep. Resolve or delete some, then save again.",
        )
    #: Two windows, one document (WORLD_CLASS_PLAN 22.1 item 5), checked
    #: before anything is written, the title included.
    refuse_if_stale(
        base_hash=body.base_hash,
        current_text=document.content,
        new_text=body.content,
        current=lambda: _full(document, session),
        noun="document",
        base_threads_hash=body.base_threads_hash,
        current_threads=document.threads,
        new_threads=None if body.threads is None else docthreads.dump(body.threads),
    )
    if "parent_id" in body.model_fields_set:
        document.parent_id = _parent_or_refuse(session, document.id, body.parent_id)
    if body.title is not None:
        document.title = body.title.strip() or document.title
    content_changed = body.content is not None and body.content != document.content
    #: Before the change lands, so the newest revision is always the version
    #: being replaced: the same rule `record_revision` follows for notes.
    #: Only on a real content change: a title-only edit or an autosave that
    #: sends the identical text must not add an entry saying nothing happened.
    if content_changed:
        _record_document_revision(session, document, body.content, source=body.revision_source)
    if body.content is not None:
        document.content = body.content
    if body.file_type is not None:
        document.file_type = filetypes.normalise(body.file_type)
    if body.threads is not None:
        document.threads = docthreads.dump(body.threads)
    document.updated_at = utcnow()
    session.commit()
    if content_changed:
        # A save (autosave included) is one of the three "committed"
        # moments core/media_process.py waits for, asked for directly,
        # OCR/captioning/vision-OCR must not run on a staged upload that
        # was only ever dropped into a document draft, not saved.
        _process_committed_media(session, document.content)
    return _full(document, session)


#: How long a burst of editing counts as one revision. Autosave fires while you
#: type, so without coalescing a ten-minute sitting would leave a hundred
#: entries seconds apart: a log nobody can read rather than a history. Five
#: minutes is long enough that one sitting is one entry and short enough that
#: coming back after lunch is a new one.
REVISION_QUIET_SECONDS = 300

#: How many unnamed versions a document keeps, newest first; named ones are kept whatever the number.
MAX_DOCUMENT_REVISIONS = document_repo.MAX_REVISIONS


def _record_document_revision(session: Session, document: Document, new_content: str, source: str = "edit") -> None:
    """Snapshot the document as it is *now*, before the caller writes `new_content`
    (`repo/documents.record_revision`, which never raises). See `DocumentRevision`."""
    document_repo.record_revision(
        session, document, source, new_content, quiet_seconds=REVISION_QUIET_SECONDS, keep=MAX_DOCUMENT_REVISIONS
    )


@router.delete("/{document_id}")
def delete_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    """To the recycle bin (WORLD_CLASS_PLAN 5 item 10), as a note goes: the
    document, its history, its notes and its reminders all stay, hidden, until
    it is restored or purged (`entry/bin.py`). It used to be the one thing in
    the app deleted outright, and its Undo made a new document with a new id."""
    document = _existing(session, document_id)
    document.deleted_at = utcnow()
    #: Its sub-pages go with it, stamped with the same moment, which is how a
    #: restore knows them from a page binned on its own earlier (D14).
    for child in document_repo.subtree(session, document.id):
        if child.deleted_at is None:
            child.deleted_at = document.deleted_at
    log_action(session, "deleted", "document", document.id, private_space.audit_title(session, document))
    session.commit()
    return {"deleted": True, "binned": True}


@router.post("/{document_id}/restore")
def restore_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    """Out of the bin, with its id and everything that pointed at it."""
    document, _was_binned = content_repo.restore(session, "document", document_id)
    session.commit()
    return _summary(document)


@router.delete("/{document_id}/purge")
def purge_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    """For good. Only a binned document, as only a binned note: a live one
    goes to the bin first, so no single press destroys a document."""
    from tessellate.entry import bin as other_bin

    document = document_repo.get_any(session, document_id)
    if document.deleted_at is None:
        raise HTTPException(status_code=409, detail="Only a document in the bin can be deleted for good.")
    log_action(session, "purged", "document", document.id, private_space.audit_title(session, document))
    with other_bin.including_binned(session):
        other_bin.purge_document(session, document)
        session.commit()
    return {"purged": document_id}


@router.put("/{document_id}/archive")
def archive_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    """Kept, but out of the way (BACKLOG §30b's named remaining scope), 
    same shape as `routes_entries.archive_entry`: never deleted, never
    auto-cleared, drops out of the Documents list, still reachable from
    the Library's Shelved filter."""
    document = DOCUMENTS.writable(session, document_id)
    if not document.archived_at:
        document.archived_at = utcnow()
        log_action(session, "archived", "document", document.id, private_space.audit_title(session, document))
        session.commit()
    return _summary(document)


@router.put("/{document_id}/unarchive")
def unarchive_document(document_id: int, session: Session = Depends(get_session)) -> dict:
    document = DOCUMENTS.writable(session, document_id)
    if document.archived_at:
        document.archived_at = None
        log_action(session, "unarchived", "document", document.id, private_space.audit_title(session, document))
        session.commit()
    return _summary(document)


class LinkBody(BaseModel):
    entry_id: int


@router.post("/{document_id}/notes", status_code=201)
def attach_note(
    document_id: int, body: LinkBody, session: Session = Depends(get_session)
) -> dict:
    """Attach an existing note to this document."""
    document = DOCUMENTS.writable(session, document_id)
    entry = get_entry(session, body.entry_id)
    if entry is None or entry.is_deleted:
        raise HTTPException(status_code=404, detail="That note could not be found.")
    link_document(session, document.id, entry.id)
    return _full(document, session)


@router.delete("/{document_id}/notes/{entry_id}")
def detach_note(
    document_id: int, entry_id: int, session: Session = Depends(get_session)
) -> dict:
    """Detach a note. The note itself is untouched, this is a connection,
    not ownership."""
    document = DOCUMENTS.writable(session, document_id)
    unlink_document(session, document.id, entry_id)
    return _full(document, session)


# --- backlinks with context, and unlinked mentions ---------------------------
#: DOCUMENTS_PLAN Phase 4 item 1. The panel used to list the *titles* of the
#: notes that link here, which reads as a lookup rather than as knowledge: you
#: learn that a connection exists and nothing about what it says. Two things
#: change that, and they are the two Obsidian and Kortex both have: the
#: sentence the link sits in, and the mentions that are not links yet.
#:
#: **Why the server does this and the client does not.** The browser holds
#: every note (`allEntries`) but no document's *content*: `_summary()`
#: deliberately never sends it, because a document runs to thousands of words.
#: A client-side scan would therefore find note backlinks and silently miss
#: every document one, which is the half-built shape this plan exists to stop.
#: One scan here answers for both kinds and defines "a mention" exactly once.



def _backlinks(session: Session, document: Document) -> dict:
    from tessellate.entry.manager_text import plain_label

    title = (document.title or "").strip()
    #: An untitled document has no name to be mentioned by; its address still finds it (L-general-3332).
    likes = [f"%{like_escape(title)}%"] if title else []
    likes.append(f"%#/{by_address.PATHS['document']}/{document.id}%")
    sources: dict[tuple[str, int], tuple[str, str]] = {}
    for like in likes:
        for row in document_repo.mentioning(session, document.id, like, BACKLINK_SOURCES_MAX):
            sources[("document", row.id)] = (row.title or "Untitled", row.content or "")
    for like in likes:
        for row in visible_notes.matching(session, like, limit=BACKLINK_SOURCES_MAX):
            sources[("note", row.id)] = (plain_label(row.content, 60) or "Untitled note", row.content or "")

    links: list[dict] = []
    mentions: list[dict] = []
    for (kind, source_id), (label, content) in sources.items():
        linked, unlinked = _backlink_spans(content, title, by_address.spans("document", document.id, content))
        links.extend(_backlink_rows(kind, source_id, label, content, linked))
        mentions.extend(_backlink_rows(kind, source_id, label, content, unlinked))
    #: A goal links to it with no sentence of its own: the step the link is on, or nothing (L-general-5404).
    for goal, step in goal_links.pointing_at(session, "document", [document.id]).get(document.id, []):
        links.append({"kind": "goal", "id": goal.id, "title": goal.title, "context": step, "hit_start": 0, "hit_end": 0, "start": 0, "end": 0})
    return {"title": title, "links": links[:BACKLINK_ROWS_MAX], "mentions": mentions[:BACKLINK_ROWS_MAX]}


@router.get("/{document_id}/backlinks")
def document_backlinks(document_id: int, session: Session = Depends(get_session)) -> dict:
    """What links here, what mentions it, and the sentence each one says it in."""
    return _backlinks(session, _existing(session, document_id))


def _block_uses(session: Session, document: Document) -> dict[str, int]:
    """How many times each block of this document is linked or embedded elsewhere:
    `[[Title#^id]]` and `![[Title#^id]]` in other documents and notes (synced blocks,
    DOCUMENTS_PLAN 26). Read from the same text the backlinks read, so there is no
    second index to fall out of step."""
    from tessellate.entry.manager_text import WIKI_LINK, wiki_target

    title = (document.title or "").strip().lower()
    if not title:
        return {}
    like = f"%{like_escape(title)}#^%"
    texts = [row.content or "" for row in document_repo.mentioning(session, document.id, like, BACKLINK_SOURCES_MAX)]
    texts.extend(row.content or "" for row in visible_notes.matching(session, like, limit=BACKLINK_SOURCES_MAX))
    uses: dict[str, int] = {}
    prefix = f"{title}#^"
    for text in texts:
        for match in WIKI_LINK.finditer(text):
            target = wiki_target(match.group(1))
            if target.lower().startswith(prefix) and len(target) > len(prefix):
                block = target[len(prefix):]
                uses[block] = uses.get(block, 0) + 1
    return uses


@router.get("/{document_id}/block-uses")
def document_block_uses(document_id: int, session: Session = Depends(get_session)) -> dict:
    """`{uses: {blockId: places}}`: the blocks of this document shown or linked elsewhere."""
    return {"uses": _block_uses(session, _existing(session, document_id))}


@router.get("/{document_id}/connections")
def document_connections(document_id: int, session: Session = Depends(get_session)) -> dict:
    """The same Connections block a note gets, for a document.

    A document's joins were split across three places before this: attached
    notes came back inside `GET /documents/{id}`, bookmarks had their own
    endpoint, and the images a document embeds were listed nowhere, you
    could only find them by reading the markdown. One shape, one request.
    """
    from tessellate.entry.service import connected_files

    document = _existing(session, document_id)
    bookmarks = [
        {"id": row.id, "title": row.title, "url": row.url}
        for row in bookmark_repo.attached_to_document(session, document.id, by_title=True)
    ]
    notes = _linked_notes(session, document.id)
    files = connected_files(session, document.content)
    return {
        "notes": notes,
        "bookmarks": bookmarks,
        "files": files,
        "total": len(notes) + len(bookmarks) + len(files),
    }


@router.get("/{document_id}/export.md")
def export_markdown(document_id: int, session: Session = Depends(get_session)) -> Response:
    """The document's own text, as a download.

    Still routed at `export.md`, the path is what the frontend and any saved
    bookmark already point at, and renaming it would break both to describe
    something the URL never guaranteed. What *does* follow the document's type
    is the file the browser saves: a Python document downloads as `.py`, not
    as a `.md` containing Python.

    The title-as-H1 preamble is markdown-only for the same reason. `# Title`
    at the top of a .py file is a comment by luck; at the top of a .json file
    it is a syntax error, and a download that will not parse is worse than one
    without a heading.
    """
    return markdown_file(_existing(session, document_id))


def markdown_file(document: Document, content: str | None = None) -> Response:
    """`export.md`'s file; `content` stands for the document's own where an added citation style has worded it."""
    content = document.content if content is None else content
    kind = filetypes.get(document.file_type)
    if kind.ext == "md":
        body = docexport.markdown_download(content, document.title)
        media_type = "text/markdown; charset=utf-8"
    else:
        body = content
        # text/plain for everything else: the browser is being asked to save
        # the file, not to run or render it, and a specific type here buys
        # nothing while inviting a helpful handler to open it.
        media_type = "text/plain; charset=utf-8"
    headers = attachment_headers(document_files.export_name(document.title, kind.ext))
    return Response(content=body, media_type=media_type, headers=headers)



@router.get("/{document_id}/export.txt")
def export_text(document_id: int, session: Session = Depends(get_session)) -> Response:
    """The words without the markdown marks, as a download (L-documents-316). A code file is its own text."""
    return text_file(_existing(session, document_id))


def text_file(document: Document, content: str | None = None) -> Response:
    content = document.content if content is None else content
    if filetypes.get(document.file_type).ext == "md":
        body = docexport.to_plain_text(docexport.markdown_download(content, document.title))
    else:
        body = content
    headers = attachment_headers(document_files.export_name(document.title, "txt"))
    return Response(content=body, media_type="text/plain; charset=utf-8", headers=headers)


@router.get("/{document_id}/export.zip")
def export_bundle(
    document_id: int, session: Session = Depends(get_session)
) -> Response:
    """The document and its pictures, as one zip (DOCUMENTS_PLAN Phase 7).

    `export.md` hands over the text, and a document with images in it then
    arrives somewhere else with `/media/…` links that resolve to nothing: the
    pictures live in this notebook and the file does not. This is the same
    markdown with every resolvable image beside it in `assets/` and its links
    rewritten to match, so it opens with its pictures showing in any markdown
    reader and needs this app for nothing.

    Markdown only. A .py or .json document has no image links to carry and a
    zip of one file is a worse download than the file.
    """
    return bundle_file(_existing(session, document_id))


def bundle_file(document: Document, shown: str | None = None) -> Response:
    from tessellate.core.media_gc import referenced_names

    kind = filetypes.get(document.file_type)
    if kind.ext != "md":
        raise HTTPException(
            status_code=400,
            detail="A bundle is for a markdown document; this one is "
            f"{kind.label}. Use the plain download instead.",
        )
    media_dir = deps.get_config().data_dir / "media"
    names = referenced_names(document.content or "")
    data, carried = docexport.bundle(document.title, document.content or "", media_dir, names, shown)
    said = document_bundle.too_big_to_import(data, MAX_IMPORT_BYTES)
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            **attachment_headers(safe_filename(document.title, "zip", "document")),
            #: What travelled, for the frontend's own message and for a test
            #: that wants the answer without opening the archive.
            "X-Assets": str(len(carried)),
            **({"X-Reimport": said} if said else {}),
        },
    )


@router.post("/{document_id}/ai-edit")
def ai_edit(
    document_id: int, body: AiEditBody, session: Session = Depends(get_session)
) -> dict:
    """Rewrite, write, or remove, three verbs on the same document-editor
    AI panel (asked for directly, reskinning it from a single rewrite
    action into a small general assistant).

    Nothing is saved here, the result comes back for the user to accept or
    reject, for all three verbs alike. An AI action that silently wrote
    into the file would be the single most destructive thing in the app.
    """
    document = _existing(session, document_id)
    instruction = writing_guides.with_guides(body.instruction.strip(), body.guides, deps.get_config()) if body.instruction.strip() else ""
    selection = body.selection.strip()
    target = selection or document.content

    if body.verb == "write":
        return _ai_write(document.content, instruction, selection)
    if not target.strip():
        raise HTTPException(status_code=400, detail="There's nothing to edit yet.")
    if body.verb == "remove":
        return _ai_remove(target, instruction, selection)
    return _ai_rewrite(target, instruction, selection)


def _ai_reply(verb: str, revised: str, thinking: str | None, replaced_selection: bool) -> dict:
    """One answer shape for the three verbs; a model that is not running hides its thinking and says why."""
    offline = drafter.was_offline(thinking)
    return {
        "verb": verb,
        "revised": revised,
        "replaced_selection": replaced_selection,
        "thinking": None if offline else thinking,
        "message": drafter.offline_message() if offline else "",
        "ollama_running": not offline,
    }


def _ai_write(content: str, instruction: str, selection: str) -> dict:
    if not instruction:
        raise HTTPException(status_code=400, detail="Say what to write.")
    inserted, thinking = drafter.compose_document_edit(
        content,
        deps.get_model_manager().for_feature("documents"),
        deps.get_ollama(),
        instruction=instruction,
        verb="write",
        context=selection,
    )
    return _ai_reply("write", inserted, thinking, False)


def _ai_remove(target: str, instruction: str, selection: str) -> dict:
    # A selection alone already says what to remove, asked for
    # directly, no need to also type "remove this" by hand.
    if not instruction and not selection:
        raise HTTPException(status_code=400, detail="Say what to remove, or select it first.")
    revised, thinking = drafter.compose_document_edit(
        target,
        deps.get_model_manager().for_feature("documents"),
        deps.get_ollama(),
        instruction=instruction or "Remove this passage entirely.",
        verb="remove",
    )
    return _ai_reply("remove", revised, thinking, bool(selection))


def _ai_rewrite(target: str, instruction: str, selection: str) -> dict:
    if not instruction:
        raise HTTPException(status_code=400, detail="Say what you'd like changed.")
    revised, thinking = drafter.compose(
        "",
        target,
        deps.get_model_manager().for_feature("documents"),
        deps.get_ollama(),
        instruction=instruction,
    )
    # The caller replaces either the selection or the whole document.
    return _ai_reply("edit", revised, thinking, bool(selection))


class AiCheckBody(BaseModel):
    """What to check: the selection when there is one, else the document."""

    selection: str = Field(default="", max_length=MAX_CODE_CONTENT)


@router.post("/{document_id}/ai-check")
def ai_check(
    document_id: int, body: AiCheckBody, session: Session = Depends(get_session)
) -> StreamingResponse:
    """Check with AI, in place (INBOX 410): findings streamed as NDJSON.

    It used to hand the document to the Chat tab with a long prompt, which
    left the editor, answered in a chat bubble with nothing to apply, and
    drew a skill suggestion over it that did not fit (INBOX 413). Now each
    finding arrives in the suggestions panel as the model writes it: the
    exact words, a one-line reason, a one-line fix. Nothing is changed here;
    the panel applies a fix only when it is pressed. Read before the stream
    starts, because the session is closed by the time the body is sent.
    """
    document = _existing(session, document_id)
    text = body.selection.strip() or (document.content or "")
    if not text.strip():
        raise HTTPException(status_code=400, detail="There's nothing to check yet.")

    def lines():
        for event in drafter.review_stream(
            text,
            deps.get_model_manager().for_feature("documents"),
            deps.get_ollama(),
        ):
            yield json.dumps(event) + "\n"

    stop = activity.StopEvent()
    return StreamingResponse(
        stop_when_gone(stop, activity.tracked_stream("generation", "Reviewing a document", lines(), about=("document", document_id), stop_event=stop, stopped_line=activity.STOPPED_DONE)),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


class RephraseBody(BaseModel):
    """A passage the writer wants alternatives for, and what is wrong with it."""

    passage: str = Field(min_length=1, max_length=2000)
    #: The checker's own message ("This sentence runs long", "its/it's"), so
    #: the model fixes the thing that was flagged rather than rewriting to
    #: taste. Optional: the toolbar can ask for alternatives to any selection.
    note: str = Field(default="", max_length=200)


@router.post("/{document_id}/rephrase")
def rephrase_passage(
    document_id: int, body: RephraseBody, session: Session = Depends(get_session)
) -> dict:
    """Two or three other ways to word one passage.

    Asked for directly: *"the listed errors in suggestions have no way to have
    the ai write a suggested replacement or multiple for the user to choose."*
    The app's own checks catch spelling, spacing and sentence length, and can
    offer a fix for the first two; for "this sentence is hard to follow" there
    is no mechanical answer and the panel could only say so.

    Nothing is saved. The alternatives come back for the writer to pick from, 
    the same rule `ai_edit` follows and for the same reason: a writing aid that
    edits the document by itself is the most destructive thing in the app.
    `options` is empty rather than an error when the model is offline or its
    reply is unusable, because "no suggestions" is a true statement and not a
    failure the writer caused.
    """
    _existing(session, document_id)
    options = drafter.rephrase(
        body.passage,
        deps.get_model_manager().for_feature("documents"),
        deps.get_ollama(),
        note=body.note,
    )
    running = deps.get_ollama().is_running()
    return {
        "options": options,
        "ollama_running": running,
        "message": "" if running else drafter.offline_message(),
    }


@router.post("/{document_id}/suggest-title")
def suggest_document_title(document_id: int, session: Session = Depends(get_session)) -> dict:
    """A name for this document, on request (INBOX 904 B17). The model writes
    it when one runs; with none, the document's own words are cut to a title
    (`composer_voice.title_for`, as for a note). Nothing is saved: the client
    renames through the same undoable path as Rename."""
    from tessellate.ai import composer_voice, librarian
    from tessellate.ai.ollama_client import OllamaError

    doc = _existing(session, document_id)
    text = strip_properties(doc.content or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="There is nothing in this document to name it from yet.")
    if deps.get_ollama().is_running():
        try:
            title = librarian.generate_title(text[:4000], deps.get_model_manager(), deps.get_ollama())
        except OllamaError:
            logger.warning("document title generation failed", exc_info=True)
            title = ""
        if title:
            return {"title": title, "by": "model"}
    title = composer_voice.title_for(text)
    if not title:
        raise HTTPException(status_code=422, detail="There is no sentence here to take a name from yet.")
    return {"title": title, "by": "composer"}


class DocumentRevisionOut(BaseModel):
    """One entry in a document's history."""

    id: int
    title: str
    source: str
    created_at: str
    #: Set on a named version, null on an ordinary sitting.
    name: str | None = None
    #: The size of the change, so the list says *how much* happened without
    #: making anyone open each entry: a history where every row looks the same
    #: is a history you have to read linearly.
    words: int
    #: Signed, against the version that replaced it: +120 words, -8 words.
    word_delta: int
    #: The same two for a code file, which is counted in lines (L-documents-297).
    lines: int = 0
    line_delta: int = 0
    preview: str


@router.get("/{document_id}/revisions", response_model=list[DocumentRevisionOut])
def document_revisions(
    document_id: int, session: Session = Depends(get_session)
) -> list[DocumentRevisionOut]:
    """This document's history, newest first.

    Asked for by name: *"can the document have edit history like git logs??"*
    Notes have had revisions for a long time and documents had none, a rewrite
    destroyed what the document used to say, with nothing but the session's own
    undo stack, which forgets on reload.

    Each row carries a word count and the signed difference against whatever
    replaced it, which is the part that makes a list of timestamps readable: a
    git log is useful because every line says how big the change was.
    """
    document = _existing(session, document_id)
    rows = document_repo.revisions(session, document_id)
    out: list[DocumentRevisionOut] = []
    #: Newest first, and each row is compared with the version that *came
    #: after* it: for the newest revision that is the document as it stands
    #: now, which is why this walks with `newer` seeded from the document.
    newer_words = cjk.prose_word_count(document.content)
    newer_lines = len((document.content or "").splitlines())
    for row in rows:
        words = cjk.prose_word_count(row.content)
        lines = len((row.content or "").splitlines())
        out.append(
            DocumentRevisionOut(
                id=row.id,
                title=row.title or document.title,
                source=row.source or "edit",
                created_at=row.created_at.isoformat(),
                name=row.name or None,
                words=words,
                word_delta=newer_words - words,
                lines=lines,
                line_delta=newer_lines - lines,
                preview=_preview(row.content or ""),
            )
        )
        newer_words = words
        newer_lines = lines
    return out


@router.get("/{document_id}/revisions/{revision_id}")
def document_revision(
    document_id: int, revision_id: int, session: Session = Depends(get_session)
) -> dict:
    """One past version, in full, so it can be read or diffed before restoring."""
    _existing(session, document_id)
    row = document_repo.revision(session, document_id, revision_id)
    return {
        "id": row.id,
        "title": row.title,
        "content": row.content,
        "source": row.source,
        "created_at": row.created_at.isoformat(),
        "name": row.name or None,
    }


class RevisionNameBody(BaseModel):
    #: Empty or blank takes the name off.
    name: str = Field(default="", max_length=120)


@router.post("/{document_id}/revisions", status_code=201)
def name_current_version(
    document_id: int, body: RevisionNameBody, session: Session = Depends(get_session)
) -> dict:
    """Name the document as it stands now (DOCUMENTS 24 row 4, Google Docs's
    "Name current version"): a revision holding the current text, never
    coalesced into by the edits after it."""
    document = DOCUMENTS.writable(session, document_id)
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="A version needs a name.")
    row = document_repo.name_version(session, document, name)
    session.commit()
    return {"id": row.id, "name": row.name, "created_at": row.created_at.isoformat()}


@router.put("/{document_id}/revisions/{revision_id}")
def rename_version(
    document_id: int,
    revision_id: int,
    body: RevisionNameBody,
    session: Session = Depends(get_session),
) -> dict:
    """Name, rename or un-name one version; the text it holds is untouched."""
    DOCUMENTS.writable(session, document_id)
    row = document_repo.revision(session, document_id, revision_id)
    row.name = body.name.strip() or None
    session.commit()
    return {"id": row.id, "name": row.name}


@router.post("/{document_id}/revisions/{revision_id}/restore")
def restore_document_revision(
    document_id: int, revision_id: int, session: Session = Depends(get_session)
) -> dict:
    """Put the document back to how it was, keeping the version being replaced.

    A restore is itself an edit, so the current text is snapshotted first, 
    restoring the wrong entry must be as undoable as the edit that made you
    want to restore. Marked `source="restore"` so the history says what
    happened rather than looking like an ordinary rewrite.
    """
    document = DOCUMENTS.writable(session, document_id)
    row = document_repo.revision(session, document_id, revision_id)
    #: Read before writing: the snapshot below adds a row and drops the oldest
    #: past the cap, which may be the one being restored.
    wanted_content = row.content or ""
    wanted_title = row.title
    _record_document_revision(session, document, wanted_content, source="restore")
    document.content = wanted_content
    if wanted_title:
        document.title = wanted_title
    document.updated_at = utcnow()
    log_action(session, "restored", "document", document.id, private_space.audit_title(session, document))
    session.commit()
    return _full(document, session)



class DocumentAiEditLogBody(BaseModel):
    """Recorded by the frontend right after it accepts an AI suggestion, 
    the write to `document.content` and the write to this changelog are two
    separate requests (accept can't itself know before_content once the
    document's already been saved), so the frontend sends both snapshots
    here rather than this route re-deriving "before" from a document it can
    no longer see the prior state of.
    """

    verb: Literal["edit", "write", "remove"] = "edit"
    instruction: str = Field(default="", max_length=500)
    selection: str = Field(default="", max_length=MAX_CODE_CONTENT)
    before_content: str = Field(max_length=MAX_CODE_CONTENT)
    after_content: str = Field(max_length=MAX_CODE_CONTENT)


class DocumentAiEditOut(BaseModel):
    id: int
    verb: str
    instruction: str
    selection_excerpt: str
    created_at: str


def _ai_edit_out(row) -> DocumentAiEditOut:  # noqa: ANN001
    return DocumentAiEditOut(
        id=row.id,
        verb=row.verb,
        instruction=row.instruction,
        selection_excerpt=row.selection_excerpt,
        created_at=row.created_at.isoformat(),
    )


@router.post("/{document_id}/ai-edit-log", status_code=201)
def record_ai_edit(
    document_id: int, body: DocumentAiEditLogBody, session: Session = Depends(get_session)
) -> DocumentAiEditOut:
    """Log one accepted AI edit, the changelog asked for directly. Prunes
    the oldest entries past `MAX_AI_EDIT_LOG_PER_DOCUMENT` so a heavily
    AI-edited document doesn't keep an unbounded pile of full-text
    snapshots forever."""
    DOCUMENTS.writable(session, document_id)  # 404 gone, 409 binned
    selection = body.selection.strip()
    excerpt = selection[:SELECTION_EXCERPT_CHARS]
    if len(selection) > SELECTION_EXCERPT_CHARS:
        excerpt += "…"
    row = document_repo.log_ai_edit(
        session, document_id, verb=body.verb, instruction=body.instruction.strip(), excerpt=excerpt,
        before=body.before_content, after=body.after_content, keep=MAX_AI_EDIT_LOG_PER_DOCUMENT,
    )
    session.commit()
    session.refresh(row)
    return _ai_edit_out(row)


@router.get("/{document_id}/ai-edit-log", response_model=list[DocumentAiEditOut])
def list_ai_edits(
    document_id: int, session: Session = Depends(get_session)
) -> list[DocumentAiEditOut]:
    """The changelog itself, newest first, asked for directly."""
    _existing(session, document_id)
    return [_ai_edit_out(row) for row in document_repo.ai_edits(session, document_id)]


@router.post("/{document_id}/ai-edit-log/{entry_id}/revert")
def revert_ai_edit(document_id: int, entry_id: int, session: Session = Depends(get_session)) -> dict:
    """Restore the document to exactly how it read before this one AI edit
    - the "undone... after they are set" half of the changelog. Records a
    fresh "revert" entry of its own (before_content = the document's
    current, about-to-be-replaced text; after_content = what this entry is
    restoring) rather than deleting anything, so the changelog stays a
    truthful record of everything that happened, including the revert
    itself, and a revert can itself be reverted.
    """
    document = DOCUMENTS.writable(session, document_id)
    entry = document_repo.ai_edit(session, document_id, entry_id)
    document_repo.revert_ai_edit(session, document, entry)
    session.commit()
    return _full(document, session)
