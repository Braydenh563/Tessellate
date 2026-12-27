"""Pydantic request/response shapes shared by the API routes."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer, model_validator

from tessellate.core.validation_copy import Said
from tessellate.entry.cleantext import is_blank
from tessellate.entry.tagnames import MAX_TAG_LENGTH, normalise_tags


def not_blank(value: str | None, what: str = "note") -> str | None:
    """Refuse text that holds nothing a reader can see: spaces, line breaks and
    zero-width characters alone. The text itself is kept as sent."""
    if value is not None and "\x00" in value:
        raise Said(f"That {what} has a hidden character in it, which cannot be stored. Take it out and try again.")
    if value is not None and is_blank(value):
        raise Said(f"That {what} is blank. Write something first.")
    return value



class SpaceCreate(BaseModel):
    # `id` is accepted for backward compatibility with older frontend
    # payloads but is always ignored, the server slugifies `name` instead
    # (routes_spaces.create_space). A client-chosen id was how "all" and
    # "default" could be created and break the reserved sentinels, so the
    # server no longer trusts it at all rather than merely validating it.
    id: str | None = None
    name: str  # an empty name gets routes_spaces' one sentence (L-general-634)
    icon: str = Field(min_length=1, default="ph-circles-four")
    #: A private space (INBOX 1727): made sealed, so it needs the vault key.
    is_private: bool = False

class SpaceUpdate(BaseModel):
    # Optional: update_space only writes fields the caller actually sent,
    # so omitting one (e.g. renaming without touching the icon) can't
    # blank out the other with None (see routes_spaces.update_space).
    name: str | None = None
    icon: str | None = Field(default=None, min_length=1)
    #: None means "leave as it is", the same convention as the two above.
    hidden_from_all: bool | None = None

class SpaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    icon: str
    #: True when this space's contents are kept out of "All spaces".
    hidden_from_all: bool = False
    #: A private space: shown with a lock, its contents sealed (INBOX 1727).
    is_private: bool = False

#: The longest a note may be, and the longest a tag may be.
#:
#: Measured 2026-09-12: a 5 MB note was accepted and took 2.26 s of blocking
#: handler time, while a 5 MB *document* was refused, because
#: a document has had a cap (`filetypes.MAX_PROSE_CHARS`) from the start and capture
#: never grew one. The same app said yes and no to the same paste depending
#: on which box it went in. This is that number, not a new opinion about how
#: long a note may be: 500,000 characters is a hundred times the longest note
#: anyone writes and a tenth of what hurt.
#:
#: The tag length cap is `entry/tagnames.MAX_TAG_LENGTH`,
#: beside the rest of the rule for what a tag may be.
MAX_NOTE_CONTENT = 500_000


#: The swatch keys a note's colour (INBOX 1479) and a category's may be, in the order the pickers draw them
#: (notes-list.js `CATEGORY_PALETTE` holds the same keys with their hexes, and `tests/test_category_colour.py` compares
#: the two). Twelve hues picked so each reads at 3:1 or better as a dot on both the lightest and the darkest surface of
#: either theme, so one hex serves light and dark.
NOTE_COLOURS = (
    "red", "orange", "amber", "lime", "green", "teal",
    "cyan", "blue", "indigo", "violet", "magenta", "pink",
)


#: Exactly `#rrggbb`: the one shape a colour of a person's own is stored in, so nothing else can reach a stylesheet.
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")


def known_note_colour(value: str | None) -> str | None:
    """A swatch key as sent, or a `#rrggbb` in lower case. The same rule for a note's, a category's and a tile's colour."""
    if value is None or value in NOTE_COLOURS:
        return value
    if HEX_COLOUR.fullmatch(value):
        return value.lower()
    raise ValueError("Pick one of the swatches, or a #rrggbb colour")


class FromDesk(BaseModel):
    """Where the words of a new or rewritten note came from, for the server to decide whether they are private
    (`entry/private_words`)."""

    from_note_id: int | None = None  #: the note these words were taken from
    from_ids: list[int] = Field(default_factory=list, max_length=20)  #: other notes they were written from
    from_desk: bool = False  #: written at the writing desk: the words themselves are looked at


class EntryCreate(FromDesk):
    content: str = Field(min_length=1, max_length=MAX_NOTE_CONTENT, description="The thought to store")
    tags: list[str] = Field(default_factory=list, max_length=200)
    pinned: bool = False  #: Written in the Favourites view (L-general-4653).
    #: The picture or file these words were read from ("/files/12", "/media/x.png"): private, and so is this.
    from_file: str | None = Field(default=None, max_length=500)
    #: GRAPH_PLAN KG4: a note type's name; its fields are written at the top.
    note_type: str | None = Field(default=None, max_length=60)

    #: Capture-default chips still showing at save: `entry/capture.py` takes a "category:X" that still holds, unless
    #: the person chose their own, and does not learn it again (L-general-2322). A "tag:y" is an offer, never taken.
    guessed: list[str] = Field(default_factory=list, max_length=20)

    #: Set by `_answer_the_input`: a tag was cut to the tag limit, said in a response header.
    tags_clipped: bool = Field(default=False, exclude=True)

    #: Not a field a note has: sent, it is answered rather than dropped silently.
    title: str | None = Field(default=None, exclude=True)

    @field_validator("title")
    @classmethod
    def _no_title(cls, title: str | None) -> str | None:
        if title is not None:
            raise Said("A note has no title field. Its first line is its title.")
        return title

    @model_validator(mode="before")
    @classmethod
    def _answer_the_input(cls, data: object) -> object:
        """A `title` is refused (a note's title is its first line), a long tag is flagged (L-general-132)."""
        if not isinstance(data, dict):
            return data
        tags = data.get("tags")
        if isinstance(tags, list) and any(isinstance(t, str) and len(t.strip().lstrip("#").strip()) > MAX_TAG_LENGTH for t in tags):
            data = {**data, "tags_clipped": True}
        return data

    @field_validator("content")
    @classmethod
    def _content_is_not_blank(cls, content: str) -> str:
        return not_blank(content)

    @field_validator("tags")
    @classmethod
    def _tags_are_labels(cls, tags: list[str]) -> list[str]:
        """A tag is a label: clipped, blank-free, each once whatever its case.

        The whole rule is `entry/tagnames.normalise_tags`, shared with the
        manager so a tag written by the AI or a rename obeys the same one.
        Blank ones drop out, which is what a trailing comma produces.
        """
        return normalise_tags(tags)
    # Guided mode: the user picks the category up front and
    # the AI janitor is skipped entirely.
    category: str | None = None
    # Train-of-thought: continue an existing entry.
    parent_id: int | None = None
    # Documents this note belongs with, attached as it is saved. Asked for
    # directly: "a way to link documents to new notes I create in the capture
    # tab". Doing it on create rather than afterwards is the point, the
    # connection is obvious while you are writing and forgotten by the time
    # the note is in a list.
    document_ids: list[int] = Field(default_factory=list, max_length=10)
    #: Reminders its own chips made before it was saved: each is this note's from its first write.
    reminder_ids: list[int] = Field(default_factory=list, max_length=50)
    #: INBOX 1695: sealed from the first write (never filed, indexed or
    #: embedded). None follows Settings, "New notes start private".
    private: bool | None = None
    # A note captured from the text-selection popup, not yet reviewed.
    is_draft: bool = False
    #: Made by a map gesture (`Entry.map_topic`): kept out of Notes and
    #: Recently added, found by search like any note.
    map_topic: bool = False
    # Where a web-reader clipping came from (BACKLOG §65): real metadata,
    # not parsed back out of the markdown blockquote `saveSelectionAsNote`
    # (app.js) still writes into `content` for portability. Both optional
    # and independent: a source without a title still renders (falls back
    # to the URL), the same as the frontend's own `clippingMarkdown` already
    # falls back.
    #: http(s) only (SEC-15, audit 2026-10-05): the card opens it, and a
    #: `javascript:` address would be one click from running in the app.
    source_url: str | None = Field(default=None, max_length=2000, pattern=r"^[Hh][Tt][Tt][Pp][Ss]?://")
    source_title: str | None = Field(default=None, max_length=300)
    #: Save now, decide the category later on a background thread.
    #:
    #: Filing asks a local model, which on a small machine is seconds, and
    #: it used to happen *inside* this request, so the composer stayed
    #: disabled behind "Filing…" for the whole of it. With this set the
    #: response comes back as soon as the note is on disk, carrying
    #: `filing_state: "pending"`; the caller polls `GET /entries/{id}/filing`
    #: (or just reloads the list) to find out where it landed.
    #:
    #: Ignored when `category` or `parent_id` decides the category anyway, 
    #: there is nothing to defer in either case.
    defer_filing: bool = False
    #: Read `#word` in the text as tags as well (INBOX 434). Opt-in, sent by
    #: the boxes a person writes a note in (Capture, Quick note, the graph's
    #: new note), never by an import or the AI, whose text is not a person
    #: labelling their own thought.
    inline_tags: bool = False
    #: The same note sent twice is saved once. The offline queue
    #: (quick-note.js) gives every note it holds a key and resends it until
    #: an answer arrives, so a save whose answer was lost on the way back
    #: (the server stopped after the commit) is answered with the note it
    #: already made rather than a second copy.
    client_key: str | None = Field(default=None, max_length=80)
    #: The note's colour from the capture card's dots (INBOX 1479).
    colour: str | None = None

    @field_validator("colour")
    @classmethod
    def _colour_is_a_swatch(cls, value: str | None) -> str | None:
        return known_note_colour(value)


class EntryUpdate(FromDesk):
    """Manual override: only provided fields change.

    A field the note cannot take is refused (422), not dropped: `{"properties": ...}` answered 200 and wrote nothing
    (L-general-2069, audit N-16). Properties are written at `PUT /entries/{id}/properties`.
    """

    model_config = ConfigDict(extra="forbid")

    #: The same two limits `EntryCreate` carries, for the same reason. A cap
    #: that only guards the create path is not a cap: every note in the
    #: notebook can be edited, so the long paste and the 50,000-character tag
    #: just arrive through `PUT` instead. Found by asking where else the
    #: shape this was fixed in can enter.
    content: str | None = Field(default=None, min_length=1, max_length=MAX_NOTE_CONTENT)
    category: str | None = None
    tags: list[str] | None = Field(default=None, max_length=200)

    @field_validator("content")
    @classmethod
    def _content_is_not_blank(cls, content: str | None) -> str | None:
        return not_blank(content)

    @field_validator("tags")
    @classmethod
    def _tags_are_labels(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return None
        return normalise_tags(tags)
    pinned: bool | None = None
    #: Keep it in every chat turn (L-chat-846).
    pinned_context: bool | None = None
    #: A swatch key to set the colour, null to clear it; left out, it stays.
    colour: str | None = None

    @field_validator("colour")
    @classmethod
    def _colour_is_a_swatch(cls, value: str | None) -> str | None:
        return known_note_colour(value)

    is_draft: bool | None = None
    #: The `content_hash` of the text this edit started from, so a save made
    #: over text another window has since changed is refused (409) rather
    #: than silently overwriting it (api/edit_conflicts.py). Optional: a
    #: writer that sends none is not checked.
    base_hash: str | None = Field(default=None, max_length=64)
    #: The tags this edit started from, for a writer that edits tags from a
    #: copy it read earlier (the graph): refused (409) when the note's tags
    #: have since changed to something else than what this save sets.
    base_tags: list[str] | None = Field(default=None, max_length=200)
    #: The text includes an Atlas suggestion the person applied before saving
    #: (Improve writing in the form): the edit is recorded as theirs and
    #: Atlas's together, so the history can say so (INBOX 446).
    ai_assisted: bool = False


class ContextBody(BaseModel):
    """Extra context appended to an existing note."""

    text: str = Field(min_length=1, max_length=10_000)


class LinkOut(BaseModel):
    link_id: int
    entry_id: int  # the entry on the other end
    preview: str  # first few words of that entry
    reason: str | None = None  # why these are connected, if anyone said or it was deduced
    # 0..1, set only when `reason` above came from embedding similarity
    # rather than from a person or the AI saying it, see EntryLink.reason_confidence.
    reason_confidence: float | None = None
    #: "out" when this note is the link's source, "in" when it is the target.
    #:
    #: `links_for_entry` has always returned both directions merged into one
    #: list, so a note could show what it was connected to but never which
    #: way round: and "this note points at that one" and "that one points at
    #: this" are different facts. Asked for by way of Kortex's own
    #: Connections block, which shows every link with an in/out arrow.
    #: Defaults to "out" so an older client (or a caller that doesn't care)
    #: reads exactly as it did before this field existed.
    direction: str = "out"
    #: GRAPH_PLAN KG3: the link's kind, what it is called from this end (its
    #: inverse name when this note is the target), and its properties.
    link_type: str | None = None
    link_label: str | None = None
    props: dict | None = None
    #: The other end's space when it differs from this note's (a move keeps
    #: the link), for the chip; null when they share one.
    space_name: str | None = None


class AttachmentOut(BaseModel):
    id: int
    filename: str
    size: int
    is_image: bool
    #: When it was attached, ISO-8601. The attachment card's facts line is
    #: kind, size and the day it came (INBOX 440 (2)); the row has always had
    #: the date, the note's payload never carried it. "" for a row without one.
    created_at: str = ""


class SimilarOut(BaseModel):
    """A near-duplicate spotted while saving."""

    id: int
    preview: str
    similarity: float


class DocumentRefOut(BaseModel):
    """Just enough of a document to name it and open it."""

    id: int
    title: str


class EntryDateOut(BaseModel):
    """A relative time phrase, and the date it resolved to.

    The phrase travels with the date on purpose: the resolution is a rule
    ("next Friday" = the Friday of next week), not a fact, and a reader can
    only disagree with it if both are visible.
    """

    phrase: str
    at: date
    precision: str = "day"
    #: "15:00" when the note said a time beside the day ("on Friday at 3pm",
    #: precision "minute"), the writer's own clock with no zone; None for a day.
    time: str | None = None


class EntryOut(BaseModel):
    id: int
    content: str
    #: Only on `/entries/{id}/related`: why this note is offered beside the
    #: one asked about (a shared tag, name or week, else "similar in meaning").
    link_reason: str | None = None
    #: A writing desk save with the vault shut: its words could not be compared with private ones (left out otherwise).
    private_unchecked: bool = False
    #: `content` is the first part only (`GET /entries?preview=`).
    content_truncated: bool = False
    #: A long note's one-line gist for its card (`ai/composer_gist`); "" for a short one.
    gist: str = ""
    #: What the whole text holds, for a row whose `content` is a part (`GET /entries?preview=`): the
    #: words (`core/cjk.word_count`, the page's own rule) and the `- [ ]` and `- [x]` task lines.
    #: None on a row that carries the whole text, where a caller counts it itself.
    word_count: int | None = None
    tasks_open: int | None = None
    tasks_done: int | None = None
    #: Whether the whole text holds a `[[wiki link]]` (the list's `is:linked`, INBOX 432), for the same rows.
    wiki_linked: bool | None = None
    #: The `#` headings of the whole text outside code fences (the note card's Headings row, S74), for the same rows.
    heading_count: int | None = None
    #: Its numbered lines, counted the same way (the card's steps chip), for the same rows.
    step_count: int | None = None
    #: The hash of `content` (api/edit_conflicts.py): an editor sends it back
    #: as `base_hash` so a save over a newer text is refused, not lost.
    content_hash: str = ""
    #: GRAPH_PLAN KG4: the `---` block at the top of the note, read, and the
    #: type it names (`type:`), if any.
    properties: dict[str, list[str]] = Field(default_factory=dict)
    note_type: str | None = None
    # A note's own leading `# Heading`, if it wrote one, not a stored,
    # separately-edited field. Editing the title is editing that line, the
    # same as editing any other line of the note; there's no second field to
    # go out of sync with the content it's supposedly titling.
    title: str | None = None
    category: str
    #: The categories a person also put the note in (L-world-class-173), never its own.
    also_in: list[str] = []
    #: The note groups it is in (L-world-class-172). Both lists are left out
    #: of the reply when empty (`_drop_empty_memberships`): most notes have
    #: neither, and `/entries` has a byte budget (tests/test_perf_budget.py).
    groups: list[str] = []
    tags: list[str]
    ai_confidence: int
    #: The app is not sure where it filed this and nobody has settled it (`manager.needs_check`, L-general-3201): the
    #: card's "Check this". The page holds no line of its own. Left out when false (the byte budget).
    filing_check: bool = False
    #: The sentences of the note that are a plan or a promise marked done (`ai/one_tick.done_sentences`), which the card
    #: draws ticked as it does a tick box. Left out when there are none.
    done_jobs: list[str] = []
    #: Offered at filing, not yet taken or discarded (INBOX 440).
    suggested_tags: list[str] = []
    #: Each offered tag's why, the words in the note that back it
    #: (WORLD_CLASS 23, decision 5).
    suggested_tag_reasons: dict[str, str] = {}
    #: Suggestions turned down on this note, which `restore` offers again.
    discarded_tags: list[str] = []
    #: "Don't suggest tags for this note" is on (brief 89).
    tag_suggest_off: bool = False
    access_count: int = 0
    last_opened_at: datetime | None = None
    #: When a person last changed the text, title, tags or category; null if
    #: never since it was written. Sort "recently edited" by this falling back
    #: to `created_at`. See `Entry.edited_at` for why not `updated_at`.
    edited_at: datetime | None = None
    parent_id: int | None = None
    pinned: bool = False
    pinned_context: bool = False
    #: The note's own colour, a swatch key (INBOX 1479); null for none.
    colour: str | None = None
    user_filed: bool = False
    # Private notes are encrypted at rest and kept out of search and the AI.
    is_private: bool = False
    # Captured from the text-selection popup, not yet reviewed.
    is_draft: bool = False
    #: A whiteboard/concept map, which is an Entry like any other (see
    #: `Entry.is_board`). The frontend had no way to tell one from a note at
    #: all, so a board could not be offered as a link target, filtered out of
    #: a note list, or labelled as what it is, every surface either treated
    #: it as a note or hard-coded a second fetch of `/whiteboard/boards`.
    is_board: bool = False
    #: "board" or "map" for a board, None for a note (`Entry.board_kind`).
    board_kind: str | None = None
    #: What a row of an answer's records is when it is not a note: "board" or "map",
    #: or a stored item's search kind ("document", "diagram", "recording", "image"...,
    #: `search/index_core.KINDS`), whose `id` is its own table's (`api/chat_items.py`).
    #: `kind_source` is the index source, which a snippet's opener needs. Both left out when null.
    kind: str | None = None
    kind_source: str | None = None
    #: A space's, saved search's or template's own text id (`search/extras.py`), where `id` can only be a number.
    kind_ref: str | None = None
    #: A reminder's "open" or "done", so its record card can offer what the list offers.
    state: str | None = None
    #: A topic a map gesture made (`Entry.map_topic`, audit UX-06).
    map_topic: bool = False
    # Where a web-reader clipping came from, when it was one (BACKLOG §65).
    source_url: str | None = None
    source_title: str | None = None
    #: Where this note sat in an imported vault (`Projects/Roadmap.md`), or
    #: "" for one written here. The Contents index groups on it, and the
    #: wiki-link resolver matches its filename, see `Entry.source_path`.
    source_path: str = ""
    #: "url", "document", "file" or "audio" for a note that came from outside,
    #: "" for one typed by hand, and its words (`entry/provenance.py`).
    source_kind: str = ""
    source_label: str = ""
    #: Which space this note is filed in. Added for INBOX 1a/38: notes
    #: carried this on the row (`Entry.workspace_id`) all along, but nothing
    #: sent it to the frontend, so a note card had no way to say which space
    #: it belonged to, and "notes from a deleted space appear in All spaces"
    #: could not be told apart from "the space's own notes were correctly
    #: kept, and these are unrelated notes that were always in Default
    #: Space." "default" is where a deleted space's notes land (see
    #: routes_spaces.py); it is a real row in `spaces`, not a sentinel, so
    #: the frontend can always resolve this against the spaces list it
    #: already loads for the switcher.
    workspace_id: str = "default"
    created_at: datetime
    deleted_at: datetime | None = None  # set only in the recycle-bin view
    archived_at: datetime | None = None  # set only when archived (BACKLOG §30b)
    links: list[LinkOut] = Field(default_factory=list)
    #: Set by `GET /entries/{id}`, which caps `links` at 100 (L-general-120), and on a `trimmed` row; None means all are listed.
    links_total: int | None = None
    #: A list row that left its links and its filing offer out (`GET /entries?light=1`): `?ids=` has them.
    trimmed: bool = False
    #: What the note holds besides words ("A sketch", "2 pictures, 1 file"), from the whole text (`entry/holds.py`).
    #: "" for words only and for a private note; left out of the reply when "".
    holds: str = ""
    attachments: list[AttachmentOut] = Field(default_factory=list)
    # Documents this note is attached to: [{"id": 3, "title": "Trip plan"}].
    documents: list["DocumentRefOut"] = Field(default_factory=list)
    # What the note's relative time phrases meant when it was written (§10A):
    # [{"phrase": "next friday", "at": "2026-08-07", "precision": "day"}].
    dates: list["EntryDateOut"] = Field(default_factory=list)
    # How this entry was filed, only present on the create response:
    # 'semantic-match' | 'llm' | 'user' | 'thread' | 'none'
    filed_by: str | None = None
    # 'done' | 'pending' | 'failed', see Entry.filing_state. A note saved
    # with `defer_filing` comes back 'pending' and settles later.
    filing_state: str = "done"
    # Near-duplicate warning: only present on the create response.
    similar: SimilarOut | None = None
    #: What filing offers beside the category and the tags (L-general-604):
    #: {"title", "links": [{"id", "name", "type", "type_label", "why"}]}; left
    #: out of the reply when it offers nothing (most notes, once answered).
    filing_offer: dict | None = None
    # GRAPH_PLAN 518: on an edit that renamed the note while other notes
    # still write `[[old]]`: {"old", "new", "notes"}, for the offer to
    # rewrite them (`POST /entries/{id}/wiki-rename`).
    wiki_rename: dict | None = None
    #: On an edit: how many reminders of its task lines were finished, reopened or reworded with it.
    reminders_moved: int = 0
    #: Of those, the ones it gave another time: {"id", "text", "was", "due_at"}.
    reminder_times: list[dict] = Field(default_factory=list)
    #: What a later note changed in this one, or this one in an earlier (`api/moved_out.py`); left out when nothing.
    moved: list[dict] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _drop_empty_memberships(self, handler):  # noqa: ANN001, ANN202
        out = handler(self)
        for key in ("also_in", "groups", "trimmed", "holds", "filing_offer", "filing_check", "done_jobs", "private_unchecked", "reminders_moved", "reminder_times", "moved"):
            if key in out and not out[key]:
                del out[key]
        #: Null on every list row (only `GET /entries/{id}` sets it); 21 bytes a row against the byte budget.
        if "links_total" in out and out["links_total"] is None:
            del out["links_total"]
        for key in ("kind", "kind_source", "kind_ref", "state"):
            if key in out and out[key] is None:
                del out[key]
        #: "" on every note written here (the page reads each as `|| ""`): about 50 bytes a row against the byte budget.
        for key in ("source_path", "source_kind", "source_label"):
            if key in out and out[key] == "":
                del out[key]
        return out


#: Lives here, not in chat_request, so routes_conversations can read it
#: without importing the chat stack (tests/test_no_import_cycles.py).
class TurnFrame(BaseModel):
    """What a composed answer showed (`composer_dialogue.turn_frame`), echoed back by the page so
    the next turn binds to it before searching (fable-composer-1110 F1). Client input: bounded
    here, and its note ids are read only through `chat_service_scope._cited_scope`, which checks each."""

    note_ids: list[int] = Field(default_factory=list, max_length=5)
    subject: str = Field(default="", max_length=80)
    person: str = Field(default="", max_length=40)
    place: str = Field(default="", max_length=60)
    ask: str = Field(default="", max_length=200)
    dates: list[Annotated[str, Field(max_length=10)]] = Field(default_factory=list, max_length=5)
    items: list[Annotated[str, Field(max_length=80)]] = Field(default_factory=list, max_length=12)
    #: The reminders, goals and documents the answer used, as {"kind", "id"} (L-chat-734); not note ids.
    refs: list[dict] = Field(default_factory=list, max_length=5)
    #: The open note the answer offered to pick up, and where a walk through its open items stands (`chat_service_walk`, L-chat-700).
    pickup: dict = Field(default_factory=dict)
    walk: dict = Field(default_factory=dict)

    def _real_walk(self) -> None:
        """Only the fields `chat_service_walk` writes come back in: a client cannot plant others."""
        self.pickup = {k: v for k, v in self.pickup.items() if k == "note_id" and type(v) is int and v > 0}
        self.walk = {k: v for k, v in self.walk.items() if (k in ("note_id", "skip") and type(v) is int and v >= 0) or (k == "editing" and v is True)}

    @model_validator(mode="after")
    def _real_days(self):  # noqa: ANN202
        self._real_walk()
        self.refs = [{"kind": r["kind"], "id": r["id"]} for r in self.refs if r.get("kind") in ("reminder", "goal", "document") and type(r.get("id")) is int]
        self.dates = [d for d in self.dates if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
        return self


class WikiRenameIn(BaseModel):
    old: str = Field(min_length=1, max_length=300)
    #: Count the links that would change, and change nothing.
    preview: bool = False


class WikiRestoreIn(BaseModel):
    id: int
    revision_id: int
    #: A hash of the text the rewrite wrote: a holder changed since is left.
    wrote: str = Field(max_length=64)


class WikiUndoIn(BaseModel):
    """What a `[[name]]` rewrite answered with, handed back to undo it."""

    notes: list[WikiRestoreIn] = Field(default_factory=list, max_length=20000)
    documents: list[WikiRestoreIn] = Field(default_factory=list, max_length=20000)
