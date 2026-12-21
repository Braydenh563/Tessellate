"""The ORM models for documents, boards, recordings, uploads, jobs and the audit log, and the sealed-column registry entries for them.

Moved out of `database.py` whole (L-world-class-914, a pure move: the classes, their order and every column unchanged); `database` imports every name back at its end, so `from tessellate.core.database import Document` and the rest read as before. This module imports `database` at its top, so it must only ever be imported by `database` itself.
"""

from __future__ import annotations

from datetime import datetime
from sqlalchemy import Boolean, ForeignKey, Integer, JSON, Float, String, Text, UniqueConstraint, text as sql_text
from sqlalchemy.orm import Mapped, mapped_column
from tessellate.core.packed_payload import PackedJSON
from tessellate.core.photo_marks import PhotoMarks
from tessellate.core.database_base import _OWN_PRIVATE, _SEALED_BY_OWNER, Base, DateTime, PermanentIds, SealedJSON, SealedText, SealedTitle, WorkspaceMixin, stamp


class Document(Base, WorkspaceMixin, PermanentIds):
    """A long-form document (the editor tab).

    Kept separate from Entry on purpose. A note is a captured thought, short,
    auto-categorised, embedded for semantic search, and surfaced by the AI. A
    document is something you sit down and write. Sharing one table would mean
    every half-written document turning up in search results and in the graph.
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(SealedTitle(200, locked="Private document"), default="Untitled")
    content: Mapped[str] = mapped_column(SealedText(), default="")
    # What kind of file this is, a bare extension, no dot ("md", "py",
    # "sql"). See core/filetypes.py for the table and why it is shared with
    # the frontend rather than duplicated there. A scalar default (not a
    # server_default or a callable) so the additive auto-migrator backfills
    # every document that existed before file types did as markdown, which is
    # what all of them are.
    file_type: Mapped[str] = mapped_column(String(20), default="md")
    #: The comment threads behind the inline `%%remark%%`s (author, time,
    #: replies, resolved), a JSON list kept beside the text and never in it
    #: (core/docthreads.py). Additive; "" is none, as every older row reads.
    #: The server default too, so a build from before the column can still
    #: insert a document into a database this one created.
    threads: Mapped[str] = mapped_column(SealedText(), default="", server_default=sql_text("''"))
    #: Where the Graph holds this document's node in place, as a note's
    #: `graph_pin_x`/`graph_pin_y` do (B78: a document node can be pinned by
    #: double-click or drag, and had nowhere to keep it). Additive.
    graph_pin_x: Mapped[float | None] = mapped_column(Float, default=None)
    graph_pin_y: Mapped[float | None] = mapped_column(Float, default=None)
    #: The document this one is a sub-page of (DOCUMENTS_PLAN D14); null is the
    #: top level. A plain integer, not a foreign key: a purge lifts the children
    #: first (`entry/bin.purge_document`), and the cycle check is the route's.
    parent_id: Mapped[int | None] = mapped_column(Integer, default=None)
    #: Sealed under the vault key, as a private note is (INBOX 1727): only a
    #: document in a private space is, and `sealed_by_space` says so.
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    sealed_by_space: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    # Same "kept, out of the way" column as Entry.archived_at/
    # Conversation.archived_at (BACKLOG §30b): never implies deletion.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: In the recycle bin since then (WORLD_CLASS_PLAN 5 item 10); null is live.
    #: Hidden from every read by `_hide_binned`; a purge is the hard delete.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: What a person files it under, as a note's own are (WORLD_CLASS_PLAN
    #: decision 65, L-world-class-393): tags a JSON string array, the category
    #: by id, properties a JSON object of name to text. Additive: "[]", null and
    #: "{}" are what every older row reads, and the selection bars write them.
    tags: Mapped[str] = mapped_column(Text, default="[]", server_default=sql_text("'[]'"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), default=None)
    properties: Mapped[str] = mapped_column(Text, default="{}", server_default=sql_text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class DocumentLink(Base):
    """A note attached to a document.

    Notes and documents are deliberately different things, a note is a
    captured thought, a document is something you sat down and write, but
    they are usually *about* the same thing, and until now there was no way to
    say so. Asked for directly: "I want a way to link documents to new notes I
    create in the capture tab; the documents and notes sections need to be
    more integrated."

    Its own table rather than a column on either side: the relationship is
    many-to-many (a document draws on several notes; a note can feed several
    documents), and neither side owns the other.
    """

    __tablename__ = "document_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class DocumentAiEdit(Base):
    """One accepted AI edit on a document, a changelog, asked for
    directly: "allow edits made by the AI to be undone or altered before
    and after they are set." Before acceptance, the AI panel's own result
    textarea already covers "altered before" (edit the suggestion, then
    accept whatever you kept). This table covers "undone... after": a
    durable, per-document history of what the AI actually applied, each
    entry revertible on its own, distinct from the app's session-only
    global undo stack (app.js's pushUndo), which still also fires on
    accept for an immediate Ctrl+Z, but forgets everything on reload. This
    is the record that survives one.

    Stores full before/after snapshots rather than a diff: documents are
    markdown text, not the kind of structured data a real diff format
    would represent as anything smaller than the text itself, and a revert
    needs to restore an exact prior state, not replay a patch against
    whatever the content happens to be *now* (which may have been edited
    by hand since). Bounded per document (`MAX_ENTRIES_PER_DOCUMENT` below,
    enforced in routes_documents.py) rather than kept forever, the same
    "a log, not an unbounded table" reasoning `taskhistory.py` uses for its
    own ring buffer: except this one has to survive a restart (a revert
    button pointing at nothing after closing the app would be worse than
    not offering one), so it is a real table, not an in-memory deque.
    """

    __tablename__ = "document_ai_edits"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    verb: Mapped[str] = mapped_column(String(10), default="edit")
    instruction: Mapped[str] = mapped_column(SealedTitle(500), default="")
    #: Whichever passage was targeted, trimmed to a display-sized excerpt, 
    #: never the full document (that's what before_content is for), just
    #: enough for the changelog entry to say what it touched.
    selection_excerpt: Mapped[str] = mapped_column(SealedTitle(200), default="")
    before_content: Mapped[str] = mapped_column(SealedText(), default="")
    after_content: Mapped[str] = mapped_column(SealedText(), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class DocumentAskTurn(Base):
    """One question put to the AI panel's Ask mode, with its answer (L-documents-300).

    A thread per document, kept so the panel reopens on what was said. Not a
    `DocumentAiEdit`: an answer changes nothing in the text, so there is no
    before and after to revert, only the exchange. Not an `AskTurn` either:
    that box answers from the whole notebook, this one from one document.
    Bounded per document by the repository, as the edit log is.
    """

    __tablename__ = "document_ask_turns"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    question: Mapped[str] = mapped_column(SealedText(), default="")
    answer: Mapped[str] = mapped_column(SealedText(), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class PageRead(Base):
    """One page of one document, as read by one of the OCR workspace's readers.

    **This table exists because the reading was being thrown away.** Reported
    twice: *"ai read the pages 1-3 in my pdf as I put it, but no text appeared
    in any of the extracted text areas?? notifications appeared saying the
    pages were read but nothing happened after that."*

    The second sentence is the diagnosis. A page read is a model round-trip of
    several seconds, and the app deliberately advertises it as a background
    task so the workspace can be closed while it runs, that is what those
    notifications are. But the result only ever existed in the HTTP response
    and in the DOM the response painted. Close the workspace, switch tab, or
    simply have the read finish after you have moved on, and the text was
    gone: reopening the document showed empty extracted-text areas, with the
    "read" notifications sitting in the panel saying it had worked.

    So each page's reading is stored as it completes, and the workspace loads
    what is already known when a document is opened. It also makes a range
    read resumable and idempotent, asking again for a page already read is
    answered from here rather than costing another pass of the model.

    Keyed by `(kind, source_id, page)`: a page can belong to an Attachment or
    to a MediaUpload, which are two different id spaces, so the kind has to be
    part of the identity. Re-reading a page replaces its row rather than
    appending: the newest reading is the one the workspace should show, and a
    history of transcriptions of the same page is not something anyone asked
    for.
    """

    __tablename__ = "page_reads"
    __table_args__ = (
        UniqueConstraint("kind", "source_id", "page", name="uq_page_read_source_page"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    #: "attachment" or "upload", see the class docstring on why this is part
    #: of the key rather than a detail.
    kind: Mapped[str] = mapped_column(String(16), index=True)
    source_id: Mapped[int] = mapped_column(Integer, index=True)
    #: Zero-based, matching the API and the page rail's own indexing.
    page: Mapped[int] = mapped_column(Integer, default=0)
    #: Which reader produced it: "vision", "ocr" or "tesseract".
    reader: Mapped[str] = mapped_column(String(16), default="vision")
    #: The model's name, or "Tesseract". Shown to the reader, because "who read
    #: this" is the first question when a transcription looks wrong.
    model: Mapped[str] = mapped_column(String(200), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    #: **A description of this page, which is not the same claim as its text.**
    #:
    #: Asked for directly: *"image captioning, how it is done and displayed
    #: needs to be refined for pdf documents and other similar documents. with
    #: graphs, images and diagrams in them."*
    #:
    #: `MediaUpload.caption` is one caption for one file, which is the right
    #: shape for a photograph and the wrong one for a twenty-page slide deck:
    #: the figures are per page, and a single sentence about "the document"
    #: describes none of them. A page already has a row here, the per-page
    #: reading lives on it, so the per-page description belongs on the same
    #: row rather than in a second table keyed the same three ways.
    #:
    #: Written and read independently of `text`: a page can be described
    #: without being transcribed and vice versa, so neither read path clears
    #: the other's column (see `_remember_page_read` and `_remember_page_caption`
    #: in routes_files.py, which is why they are two functions).
    #:
    #: Additive columns with scalar defaults, so the auto-migrator in this
    #: module backfills every existing `page_reads` row with `""` rather than
    #: needing a migration of its own, the same treatment every other column
    #: added to this schema has had.
    caption: Mapped[str] = mapped_column(Text, default="")
    #: Which model wrote `caption`, surfaced in the UI for the same reason
    #: `model` is: a description is one model's guess, not the app's opinion.
    caption_model: Mapped[str] = mapped_column(String(200), default="")
    #: **Where the optical reader saw each block on this page**, as the JSON
    #: body of an `OcrRegionsOut` (width, height, regions). Empty when nothing
    #: optical has looked at this page.
    #:
    #: Reported (INBOX 314): *"the tesseract generates it continuously not only
    #: the first time or when prompted by the iser"*. The regions route ran
    #: Tesseract on every request and kept nothing, and the workspace asks it
    #: again every time the page on screen changes, which in scroll mode is
    #: every page you scroll past. Where a block sits on a page is a property
    #: of that page, so it is stored beside that page's reading rather than
    #: worked out again for every look.
    #:
    #: **Not a reading, and deliberately not stored as one.** `text` above is a
    #: transcription somebody asked for; this is what the reader saw while the
    #: page was merely on screen. The Files row's "N pages read" badge and
    #: `_page_read_text_map` are built on `text`, and a look must not inflate
    #: either, so this gets its own column rather than filling that one.
    #:
    #: Cleared whenever the page is read again (`_remember_page_read`), and
    #: taken with the row when the reading is deleted: a cache that outlives
    #: what it caches is a lie about the page.
    #:
    #: Additive with a scalar default, so the auto-migrator backfills every
    #: existing `page_reads` row with `""`, the same treatment `caption` had.
    regions: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class BinnedReading(Base):
    """A deleted OCR reading, kept in the bin (WORLD_CLASS_PLAN 28.4 row 2).

    Deleting a reading used to take it away for good: a page's `PageRead` row
    was dropped and an image's `ocr_text` cleared, so "You can read it again
    any time" was the only way back, and that needs a working reader. Now the
    text goes here first, the Library's Bin lists it beside notes, documents
    and reminders, and restoring it writes it back where it came from.

    `field` says where: "page" (a `PageRead` row, `page` set), or "ocr_text" /
    "vision_ocr_text" (the whole-file reading of a MediaUpload or Attachment).
    A new table, so `create_all` builds it: no migration, as `jobs`.
    """

    __tablename__ = "binned_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: "attachment" or "upload", `PageRead.kind`'s two id spaces.
    kind: Mapped[str] = mapped_column(String(16), index=True)
    source_id: Mapped[int] = mapped_column(Integer, index=True)
    field: Mapped[str] = mapped_column(String(24), default="page")
    page: Mapped[int] = mapped_column(Integer, default=0)
    reader: Mapped[str] = mapped_column(String(16), default="")
    model: Mapped[str] = mapped_column(String(200), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    caption: Mapped[str] = mapped_column(Text, default="")
    caption_model: Mapped[str] = mapped_column(String(200), default="")
    #: The file's name when it was binned, so the Bin can say what it was a
    #: reading of without a join to a row that may itself be gone.
    label: Mapped[str] = mapped_column(String(300), default="")
    deleted_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, index=True)


class Recording(Base, WorkspaceMixin, PermanentIds):
    """A recording is an object, not an attachment (WORLD_CLASS_PLAN "Audio
    in the notebook", decision 2): its own identity, opened on its own, and
    pointed at from any number of notes, like a board or a map.

    `mime` is the container the browser's MediaRecorder actually produced
    (webm or ogg carrying opus, mp4 on Safari, wav from a trim), checked
    against the file's first bytes (decision 3: never called mp3). Saved in
    10-second chunks while it records (`state` "recording"), so a tab that
    dies keeps all but the last few seconds; a stale "recording" row is
    finished by `core/recordings.recover_stale` on the next open. A trim
    writes a new row (`source_id` the original), and the original stays
    until the bin is emptied. A new table, so `create_all` builds it.
    """

    __tablename__ = "recordings"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(SealedTitle(200, locked="A private recording"), default="")
    mime: Mapped[str] = mapped_column(String(80), default="audio/webm")
    #: The stored, random name under `data_dir/recordings`; never a path the
    #: client chose.
    filename: Mapped[str] = mapped_column(String(140), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    #: The waveform the recorder drew, as a JSON list of 0 to 100 levels.
    peaks: Mapped[str] = mapped_column(Text, default="[]")
    #: Markers pressed while recording, a JSON list of milliseconds.
    markers: Mapped[str] = mapped_column(Text, default="[]")
    #: The add-on's transcript, a JSON list of `{start, end, text, speaker}`
    #: in milliseconds (WORLD_CLASS 28.5 row 7, `core/transcript.py`); added
    #: by the auto-migrator to a database made before it.
    segments: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    #: The meeting note it was recorded into, if any (no foreign key: the
    #: note may be binned and purged while the recording is kept).
    entry_id: Mapped[int | None] = mapped_column(Integer, default=None, index=True)
    source_id: Mapped[int | None] = mapped_column(Integer, default=None)
    #: What a row made from `source_id` is: "trim", or "enhanced" (the
    #: high-pass and loudness normalise on save, UI_MODERNISATION V3); "" for
    #: a recording as it was made. A scalar default, so the additive
    #: auto-migrator backfills old rows.
    derived: Mapped[str] = mapped_column(String(16), default="")
    state: Mapped[str] = mapped_column(String(16), default="recording")
    #: Set when a stale recording was finished by recovery, so the app can
    #: say "Recording recovered" once.
    recovered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, index=True)


class DocumentRevision(Base):
    """A document's text as it was before an edit, the history behind "can the
    document have edit history like git logs??", asked for by name.

    Notes have had `EntryRevision` for a long time and documents had nothing:
    rewriting one destroyed what it used to say, with no way back beyond the
    session's own undo stack, which forgets on reload. `DocumentAiEdit` covered
    the *AI's* edits only: a person's own rewrite left no trace at all.

    Written before the change lands, so the newest revision is always the
    version being replaced, and stored as whole snapshots rather than diffs for
    the reason `DocumentAiEdit` already gives: a restore has to reproduce an
    exact prior state, not replay a patch against text that may have been
    edited by hand since.

    **Not one row per keystroke.** Autosave fires while you type, and a history
    with two hundred entries five seconds apart is not a history, it is a log
    nobody can read. `routes_documents` coalesces: an edit within
    `REVISION_QUIET_SECONDS` of the last revision replaces it rather than
    adding one, so a sitting at the keyboard becomes a single entry and
    coming back an hour later becomes another. That is what makes the list
    read like a git log rather than like a keylogger.
    """

    __tablename__ = "document_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    title: Mapped[str] = mapped_column(SealedTitle(200), default="")
    content: Mapped[str] = mapped_column(SealedText(), default="")
    #: How the change was made: "edit" (a person), "ai" (an accepted AI
    #: suggestion), "restore" (rolled back to an earlier revision). Shown in
    #: the list, because "who changed this" is the first question a history
    #: answers.
    source: Mapped[str] = mapped_column(String(10), default="edit")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: A named version (DOCUMENTS 24 row 4, Google Docs's "Name current
    #: version"): null for an ordinary sitting. A named row is never coalesced
    #: into by the next edit, so the text it names stays the text it names.
    name: Mapped[str | None] = mapped_column(String(120), nullable=True, default=None)


class WhiteboardNode(Base, WorkspaceMixin, PermanentIds):
    """A note card placed on the whiteboard canvas."""

    __tablename__ = "whiteboard_nodes"

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id"), default=None)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[int] = mapped_column(Integer, default=0)
    #: A card's own size: asked for directly ("resizing... cards"). Nullable:
    #: unset means "auto", the CSS-sized ~250x150 every card used before this
    #: existed, so an old row (and the auto-migrator's own NULL backfill for
    #: it) renders exactly as it always did.
    width: Mapped[float | None] = mapped_column(Float, default=None)
    height: Mapped[float | None] = mapped_column(Float, default=None)
    #: Degrees, clockwise, about the card's own centre. Asked for directly
    #: ("rotations"); nullable/unset renders identically to 0 (no rotation),
    #: same reasoning as `width`/`height` above.
    rotation: Mapped[float | None] = mapped_column(Float, default=None)
    #: A persisted group (Ctrl+G): unlike `wbMultiSelection`'s own in-memory
    #: set, this survives a reload. An opaque client-generated id, not a
    #: foreign key to anything: a group spans three different tables (nodes,
    #: sketches, objects), so there is no one row for it to point at.
    group_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)
    #: Locked in place (WHITEBOARD_PLAN decision 15): the board lets the
    #: pointer through it until it is unlocked. A column here because a card
    #: has no data blob; a sketch and an object keep the flag in theirs.
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    #: A comment thread on the card (WHITEBOARD_PLAN decision 17), a JSON list
    #: of `{id, text, at}`; a sketch and an object keep theirs in their data.
    #: Sealed with the card's note or its board (L-whiteboard-204): stored as
    #: JSON text either way, so the column's stored form did not change.
    comments: Mapped[list | None] = mapped_column(SealedJSON(), default=None)
    #: Hidden from the board by the Layers tab's eye (WHITEBOARD_PLAN decision
    #: 27): drawn nowhere, exported nowhere, skipped by search and the Tab
    #: walk. A column here because a card has no data blob; a sketch and an
    #: object keep the flag in theirs.
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    #: The board outbox's name for this create, as on a sketch (L-whiteboard-109): a resend gets the card it made.
    client_key: Mapped[str | None] = mapped_column(String(80), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, onupdate=stamp)


class WhiteboardSketch(Base, WorkspaceMixin, PermanentIds):
    """A freehand sketch placed on the whiteboard canvas."""

    __tablename__ = "whiteboard_sketches"

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id"), default=None)
    # The strokes data (JSON/SVG). Can be encrypted at rest later if needed.
    data: Mapped[str] = mapped_column(SealedText(locked="{}"))
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[int] = mapped_column(Integer, default=0)
    group_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)
    #: The board outbox's name for this create (L-whiteboard-109): a resend whose answer was lost gets
    #: the sketch the first send made, not a second one. Additive; `_add_missing_columns` adds it.
    client_key: Mapped[str | None] = mapped_column(String(80), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, onupdate=stamp)


class WhiteboardObject(Base, WorkspaceMixin, PermanentIds):
    """A freeform item on the whiteboard that isn't tied to a note: a pasted/
    dropped/uploaded image, or a text box, the two things asked for
    directly ("I want the whiteboard to basically be like OneNote and
    Microsoft Whiteboard") that a card (always wraps an existing note) and a
    sketch (a path, not a placeable rectangle) don't cover.

    One table with a `kind` discriminator rather than two, an image and a
    text box already share every other column (board, position, size), and
    the two things that differ (a media URL vs. styled text) both fit in one
    JSON `data` blob the same way a sketch's own stroke data already does.
    """

    __tablename__ = "whiteboard_objects"

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id"), default=None)
    kind: Mapped[str] = mapped_column(String(20))
    #: image: {"url": "/media/..."}. text: {"content": str, "color": str, "font_size": int}.
    #: A mindmap node (MINDMAP_PLAN.md §5.3) uses the same two shapes: a
    #: `topic` carries its own `content`, a `note`/`document`/`file`/`link`
    #: node carries the id of the library item it stands for in `ref_id`, and
    #: both may carry `collapsed`/`pinned`.
    data: Mapped[str] = mapped_column(SealedText(locked="{}"))
    #: This node's parent in a mindmap's tree: NULL for a root topic and for
    #: every object on an ordinary whiteboard, which is what makes the map a
    #: *mode* of the board rather than a second data model (MINDMAP_PLAN.md
    #: §4, option B). Cross-branch links stay what they always were: link
    #: sketches, which are a general graph and are not this.
    #:
    #: **Deliberately not a `ForeignKey("whiteboard_objects.id")`**, for the
    #: same reason `Entry.filing_similar_id` isn't one either, plus one that
    #: is specific to this column:
    #:
    #: - the additive auto-migrator (`_add_missing_columns`) can only `ALTER
    #:   TABLE ... ADD COLUMN`, so a declared constraint would exist on
    #:   freshly created databases and *not* on any database that predates
    #:   this column. A rule enforced on some installs and not others is worse
    #:   than one enforced in code on all of them;
    #: - `PRAGMA foreign_keys=ON` is set, so a bulk `DELETE` that happens to
    #:   remove a parent before its child (deleting a space, purging a board)
    #:   would fail on row order alone.
    #:
    #: So the tree is enforced where it is read and written, 
    #: `routes_whiteboard.py` deletes a subtree with its root and refuses a
    #: re-parent that would make a node its own ancestor, and every reader
    #: treats a `parent_id` pointing at a row that is gone, or at a row on
    #: another board, as a root. That is the behaviour a dangling pointer
    #: should have anyway: a branch whose parent vanished is still a branch.
    parent_id: Mapped[int | None] = mapped_column(Integer, default=None, index=True)
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[float] = mapped_column(Float, default=200.0)
    height: Mapped[float] = mapped_column(Float, default=120.0)
    #: Degrees, clockwise, about the object's own centre: same reasoning as
    #: `WhiteboardNode.rotation`.
    rotation: Mapped[float | None] = mapped_column(Float, default=None)
    group_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)
    #: The board outbox's name for this create, as on a sketch (L-whiteboard-109): a resend gets the object it made.
    client_key: Mapped[str | None] = mapped_column(String(80), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, onupdate=stamp)


class MediaUpload(PhotoMarks, Base, WorkspaceMixin, PermanentIds):
    """Every file `/media/upload` has ever produced: an image pasted or
    dropped into a *note's* own markdown, unlike a whiteboard image object
    (`WhiteboardObject`), had no row tracking it at all: nothing could list
    it, delete it, or tell a live note apart from one whose image had
    already been removed from disk by hand (ROADMAP.md item 20a). One row
    per upload, regardless of where the resulting `/media/...` url ends up
    being pasted, a note's markdown, a whiteboard object, a document, so
    a single gallery and a single delete path cover all of them.
    """

    __tablename__ = "media_uploads"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: The stored, random filename, `/media/{filename}` serves it.
    filename: Mapped[str] = mapped_column(String(140))
    #: What the uploader's own file was called, kept for a readable gallery
    #: label only: never used to resolve a path. Sealed in a private space (L-general-451).
    original_name: Mapped[str] = mapped_column(SealedTitle(300, locked="A private file"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: Local OCR text (core/ocr.py), filled in on a background thread after
    #: upload: NULL means "not extracted yet or nothing found", never
    #: distinguished from each other, since neither blocks the upload and a
    #: caller only ever wants "is there searchable text here at all".
    #: Populated for raster images only (`ocr.OCR_SUFFIXES`); a PDF upload
    #: stays NULL forever, honestly, no page-rasterisation step exists.
    ocr_text: Mapped[str | None] = mapped_column(SealedText(), default=None)
    #: A vision model's own description of the image (`ai/captioning.py`),
    #: filled in on a background thread after upload, same NULL convention
    #: as `ocr_text` above: "not captioned yet or no vision model available",
    #: never distinguished, since neither blocks the upload. Written once and
    #: left alone after that (a caption an AI or a person already read and
    #: trusted must not silently change under them) unless the user presses
    #: Regenerate: see `routes_files.caption_media`.
    caption: Mapped[str | None] = mapped_column(SealedText(), default=None)
    #: Which model wrote the caption currently stored, or NULL when there is
    #: no caption or it was only ever typed by hand. Asked for directly: a
    #: caption with no visible author reads as this app's own opinion rather
    #: than one specific (possibly wrong) model's guess. Reset to NULL when
    #: the caption is cleared back to empty, same as `caption` itself.
    caption_model: Mapped[str | None] = mapped_column(String(200), default=None)
    #: True once a person has typed over an AI caption (or typed one from
    #: scratch): `caption_media`'s `text` path is the only way this is set.
    #: `caption_model` is left as whichever model wrote the caption *before*
    #: the edit (or NULL if there never was one) rather than cleared, so the
    #: badge can still say "started as granite3-vision, edited by you"
    #: instead of losing that history the moment someone fixes a typo.
    caption_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Verbatim text a vision model transcribed from the image
    #: (`ai/vision_ocr.py`), distinct from `ocr_text` above (Tesseract,
    #: local and exact) and from `caption` (a natural-language description,
    #: not a transcription). Asked for directly as a separate "extractor
    #: mode": Tesseract fails on handwriting, low-contrast photos and most
    #: non-Latin scripts, all of which a vision model can often still read.
    #: NULL until run: manual-trigger only (`POST /media/{id}/vision-ocr`),
    #: never automatic on upload, since it is a full model round trip a
    #: person opts into rather than something every upload should pay for.
    vision_ocr_text: Mapped[str | None] = mapped_column(SealedText(), default=None)
    #: Which model produced `vision_ocr_text`, or NULL when there is none, 
    #: same "credit the model, not the app" reasoning as `caption_model`.
    vision_ocr_model: Mapped[str | None] = mapped_column(String(200), default=None)
    #: Bytes on disk, written once at upload time (PLAN.md §0 P6). Before this
    #: column existed, `GET /media` computed it by calling `Path.stat()` on
    #: every row on every single request, fine at a handful of files, a
    #: measured, avoidable disk hit at a few thousand. NULL means "uploaded
    #: before this column existed" (the additive auto-migrator's own
    #: NULL-backfill for a column with no scalar default), not "empty file", 
    #: `list_media` backfills any NULL it finds once, from a real `stat()`,
    #: and never stats again after that.
    size_bytes: Mapped[int | None] = mapped_column(Integer, default=None)
    #: True while a private note embeds this file (SEC-A2). A locked note's
    #: text is ciphertext, so nothing else says which files are its pictures;
    #: the flag lets a locked session refuse the file and its readings, and
    #: seals its bytes and text (L-general-784, `entry/private_files.py`).
    #: Cleared only with the key, once no private note embeds it: a stale
    #: True costs a picture staying sealed, never a leak.
    in_private_note: Mapped[bool] = mapped_column(Boolean, default=False)
    #: A picture placed on a board or map stays there (owner-1026b K18): no
    #: Library row, no search hit, no caption or reading job, until the person
    #: chooses Save to Library (`POST /media/{id}/library`), which clears this.
    board_only: Mapped[bool] = mapped_column(Boolean, default=False)
    #: What a person files it under, as a note's own are (WORLD_CLASS_PLAN
    #: decision 65, L-world-class-393): tags a JSON string array, the category
    #: by id, properties a JSON object of name to text. Additive: "[]", null and
    #: "{}" are what every older row reads, and the selection bars write them.
    tags: Mapped[str] = mapped_column(Text, default="[]", server_default=sql_text("'[]'"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), default=None)
    properties: Mapped[str] = mapped_column(Text, default="{}", server_default=sql_text("'{}'"))


class JobRun(Base):
    """The last run of each kind of background or on-demand job (INBOX 438).

    **One row per `kind`, not one per run.** The question this answers is
    "when did the search index last rebuild, and did it work?", which is a
    lookup by kind; a history of every run is `core/taskhistory.py`'s ring
    and the audit log's job, and a table that grows by one row per upload
    would need a cleanup job this one does not. Written only through
    `core/jobruns.py`'s `job_run`, so every job reports the same shape.

    `status` is "running", "ok", "failed" or "cancelled". A person stopping a
    job is not a failure, and reporting it in red teaches people to ignore
    red. `result` is the one-line success summary ("indexed 412 notes") and
    `error` the one-line reason a run failed; at most one of them is set.
    """

    __tablename__ = "job_runs"

    kind: Mapped[str] = mapped_column(String(40), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    status: Mapped[str] = mapped_column(String(12), default="running")
    result: Mapped[str] = mapped_column(String(400), default="")
    error: Mapped[str] = mapped_column(String(400), default="")
    duration_ms: Mapped[float | None] = mapped_column(Float, default=None)


class JobRunLog(Base):
    """One finished run, kept across restarts (L-world-class-570).

    `JobRun` is the last run of each kind; this is the History tab's list of
    every run, with its origin, why and process lines, so a restart no longer
    empties it. Written at a run's finish from `core/jobruns.py`'s ledger entry
    and pruned there (`jobruns.KEEP_ROWS` rows, `KEEP_DAYS` days by the
    person's own clock), so it cannot grow without end.
    """

    __tablename__ = "job_run_log"

    run_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), default="")
    #: A chat run's quote the question: sealed with a vault (L-general-960, `jobrun_log.persist`).
    title: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    label: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    origin: Mapped[str] = mapped_column(String(20), default="")
    why: Mapped[str] = mapped_column(String(400), default="")
    outcome: Mapped[str] = mapped_column(String(12), default="completed")
    detail: Mapped[str] = mapped_column(String(400), default="")
    started: Mapped[float] = mapped_column(Float, default=0.0)
    ended: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, default=None)
    count: Mapped[int] = mapped_column(Integer, default=1)
    lines: Mapped[list] = mapped_column(JSON, default=list)
    #: The person's own clock when it ended: what the 30-day prune reads.
    logged_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class ActivityRun(Base):
    """One Agent runs row of the Activity panel, kept across a reload (L-chat-1113).

    `JobRunLog` is the History tab's list of server runs; this is the panel's
    own list as the reader saw it: a chat turn's plan, skill or agent run with
    its steps and tool calls, which only the browser drew. Written when a run
    ends and pruned to `core/activity_runs.KEEP_ROWS`.
    """

    __tablename__ = "activity_runs"

    run_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="")
    #: An agent run is named by the question it answered: sealed with a vault, as `JobRunLog.title`.
    name: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    icon: Mapped[str] = mapped_column(String(40), default="")
    state: Mapped[str] = mapped_column(String(12), default="done")
    detail: Mapped[str] = mapped_column(String(400), default="")
    started: Mapped[float] = mapped_column(Float, default=0.0)
    ended: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    #: `[{"text", "state", "tools": [label, ...]}]`, the steps as the row drew them.
    steps: Mapped[list] = mapped_column(JSON, default=list)


class DurableJob(Base):
    """One piece of queued background work that outlives the process
    (WORLD_CLASS_PLAN B2). Written only through `core/jobstore.py`.

    **One row per job, unlike `JobRun`'s one per kind**: the question here
    is "what was unfinished when the app closed", which is a row per thing
    to do. Finished rows are pruned at launch (`jobstore.prune`), so the
    table holds the work in hand plus a short tail of what ended.

    `state` is "queued", "running", "done", "failed" or "cancelled". A row
    is *running* only while `owner` (a process token) holds an unexpired
    `lease_until`, which its heartbeat renews; a running row whose lease has
    lapsed belongs to a process that is gone, and is queued again.
    `payload` is the JSON arguments of the handler `kind` names in
    `jobstore.HANDLERS`, never code. The handler re-establishes the space
    itself, as `_file_entry_in_background` does; `workspace_id` only says
    whose job it is, for `/jobs` (null: notebook-wide, shown in every space).
    `schema_version` is the app's `jobstore.SCHEMA_VERSION` when written: an
    older app leaves a newer row alone rather than run arguments it may
    misread (L-general-1631; the two columns are migration c7e2a9d4f1b3).
    """

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    state: Mapped[str] = mapped_column(String(12), default="queued", index=True)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    #: The pool's dedupe key as JSON, so a resumed job still dedupes against
    #: a fresh request for the same picture.
    dedupe_key: Mapped[str | None] = mapped_column(String(300), default=None)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    owner: Mapped[str] = mapped_column(String(64), default="")
    lease_until: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    heartbeat: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    result: Mapped[str] = mapped_column(String(400), default="")
    error: Mapped[str] = mapped_column(String(400), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    schema_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    workspace_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)


class UserPreference(Base):
    """Agent Memory Streams: Learned preferences and instructions appended by the AI."""

    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    #: True while the *model* has proposed this and the user has not answered.
    #: A proposal is not in the prompt and is not "off", those are different
    #: states and the UI shows them differently. Asked for directly: "can the
    #: ai pick up things and suggest the user adds it as a preference in that
    #: section with an accept or deny or similar popup??"
    #:
    #: The distinction matters beyond tidiness. `save_user_preference` used to
    #: write a standing instruction into every future prompt with no
    #: confirmation of any kind, the tool's own description said "quietly
    #: append", so a model that misread one sentence could give itself a
    #: permanent rule the user never agreed to and would only find by opening
    #: a settings page they had no reason to visit.
    #:
    #: Scalar default (not a server_default or a callable) so the additive
    #: auto-migrator backfills every preference that existed before proposals
    #: did as already-accepted, which is what they are.
    proposed: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Who proposed it (L-chat-355): "" for Atlas in a chat, "mcp:<client>" for an outside program,
    #: "outside" for a turn that had read outside text. Settings, Memory names it beside the question.
    source: Mapped[str] = mapped_column(String(60), default="")
    #: Which tier it sits in (L-chat-845): "core" rides every turn's persona (budgeted), "recall" is searched per turn
    #: and rides only when it bears on the question, "archive" is kept and never sent. Existing rows are core.
    tier: Mapped[str] = mapped_column(String(8), nullable=False, default="core", server_default="core")


class AuditLog(Base):
    """Every meaningful action, logged from the start (plan §4), and since
    Brief 7 the event log the rest of the app replays (WORLD_CLASS_PLAN B1).

    One table, not two: this row already carried the action, the entity and
    the time, and a second `events` table beside it would have meant two
    half-histories, each missing whatever the other recorded. `actor` and
    `payload` are what it lacked, so they were added here.

    `core/events.py` is the only writer (`manager.log_action` delegates to
    it) and the only reader that interprets `payload`.
    """

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[str] = mapped_column(String(50))  # created/edited/deleted/...
    entity_type: Mapped[str] = mapped_column(String(50))  # entry/category/...
    entity_id: Mapped[int | None] = mapped_column(Integer, default=None)
    #: Sealed only when `events.record` marks it (a typed question, L-general-637); locked reads as the placeholder.
    detail: Mapped[str | None] = mapped_column(SealedText(locked="question hidden"), default=None)
    #: Who did it: `user`, `ai:<tool or skill>`, or `system:<job>`. Free text
    #: rather than an enum because the tail of it (which tool, which job) is
    #: the half a reader actually wants, and an enum would have to be widened
    #: every time a skill is added. Defaults to `user`: an event with no
    #: stated actor came from somebody pressing something, which is what the
    #: pre-Brief-7 rows were, so the backfill default tells the truth about
    #: them too.
    actor: Mapped[str] = mapped_column(String(60), default="user")
    #: The whole value of every field this action set, not a diff:
    #: `{"before": {...}, "after": {...}}` for a change, plus whatever else
    #: the action needs to be replayable (a purge carries `{"ids": [...]}`).
    #: Whole values because `events.replay` rebuilds a note by applying each
    #: `after` in order, and a diff would need every earlier event to be
    #: present and correct to mean anything at all.
    payload: Mapped[dict | None] = mapped_column(PackedJSON, default=None)  # long strings compressed (L-general-1571)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


# How `database._sealed_owner_private` finds a row's owner: a picture is private while a private note embeds it,
# a document's revision, AI edit and ask turn are sealed as their document is.
_OWN_PRIVATE[MediaUpload] = "in_private_note"
_SEALED_BY_OWNER.update({cls: (Document, "document_id") for cls in (DocumentRevision, DocumentAiEdit, DocumentAskTurn)})
