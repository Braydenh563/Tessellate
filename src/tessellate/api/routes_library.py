"""Everything you made before, in one list (§4, §36F).

The Library is the app's *finding* surface, and the decision behind it is worth
stating because it is what makes it worth building at all: **it replaces two
surfaces rather than sitting beside them.** A "library" that duplicated the
Documents tab and the conversation sidebar would be a third place to look for
things that already had two, which is worse than no library. So the Documents
tab's list moves here, the chat sidebar's list moves here, and the tab bar gets
no longer: it was already at the width where another tab hurts (measured: it
wraps to a second row below about 1350px).

The list is assembled **here** rather than in `app.js` out of four fetches, for
the reason `routes_tasks.py` gives for background jobs: a surface that stitches
its own list from whatever endpoints happen to exist is a surface that silently
misses the next thing anybody adds. One shape, one place to add a kind to.

What it does *not* do is filter or sort. Those are the Library's first-class
controls and they have to feel instant as you type, which means the client owns
them and the server hands over the whole (bounded) list once.
"""

from __future__ import annotations

import json
import re

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from tessellate.core import cjk, filetypes, question_seal
from tessellate.core.database import (
    Conversation,
    Entry,
    like_escape,
)
from tessellate.core import reading_bin, recordings
from tessellate.core.deps import get_session
from tessellate.entry import highlights as note_highlights
from tessellate.entry.manager import shown_tags
from tessellate.entry.manager_text import extract_title, join_blocks, readable_embeds, remove_title, strip_inline_markdown
from tessellate.entry.properties import strip as strip_properties
from tessellate.api import library_found, study_sets
from tessellate.repo import content as content_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import library as library_repo
from tessellate.repo import tags as tags_repo

router = APIRouter(tags=["library"])

#: Per kind, not overall. A notebook with 300 documents and 4 chats should not
#: hand back 300 documents and no chats, every kind gets its own allowance, so
#: the filter chips are never empty for a reason nobody can see.
PER_KIND_LIMIT = 200
#: The document type a diagram is (1546 D5): listed as `kind: "diagram"`, counted apart.
DIAGRAM_FILE_TYPE = "mmd"

def _like(query: str) -> str:
    """`query` as a literal LIKE pattern (see `like_escape`): a search for
    "100%" is not a search for everything starting with 100."""
    return f"%{like_escape(query)}%"


#: Enough of a thing to recognise it, not enough to render a card that scrolls.
PREVIEW_CHARS = 160

#: A note's own words *are* the note, there is no title to fall back on and no
#: filename to recognise it by, so 160 characters was cutting most cards off
#: mid-sentence. Reported: "I can't see a lot of the response in the cards."
NOTE_PREVIEW_CHARS = 420

#: A log line's detail is the whole of what it says. Clipping it to a preview
#: length made "majority of the logs cut off in half", which is a log that has
#: stopped being a record.
ACTIVITY_DETAIL_CHARS = 400


#: Heading/blockquote markers, stripped before the whitespace collapse below
#: erases the line starts they depend on. The frontend card renderer does
#: this same strip (app.js's `libraryCard`) for markers still at a real line
#: start, but a document's *second* heading: "## Introduction" partway
#: through the file: only reads that way before `" ".join(text.split())`
#: below turns every newline into a space; after that it is indistinguishable
#: from a mid-sentence "##". Reported directly: a document's preview showed
#: the raw `##`.
_MD_BLOCK_MARKER = re.compile(r"^(?:#{1,6}\s+|>\s?)", re.MULTILINE)
#: A code fence's own line (``` or ~~~ and its language): markers, not words.
#: The code between the fences stays; the opening line's `py` went with it.
_MD_FENCE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[^\n]*$", re.MULTILINE)

#: The rest of what a one-line preview must not show (the owner, with a
#: Library screenshot: "inline md characters show in the document
#: descriptions", the rows reading `[[# Girl with bell]]`, `**bold** and
#: *italic*` and `| Example Table | |------|`). In order: a table's rule
#: line goes whole; a list marker at the start of a line goes; a wiki link
#: becomes its title (the alias when it has one, the `#` of a heading link
#: dropped); a table's pipes become spaces; and any bold, underline or
#: strike marker `strip_inline_markdown` could not pair (a marker split by
#: the clip, or a run like `***`) goes on its own rather than surviving as
#: `Offline Links**:`.
#: **Spaces and tabs, never `\s`, in the two line-shaped patterns.** `\s`
#: crosses newlines, so at every line start `^\s*` swallowed all the blank
#: lines after it and failed, once per line: cubic in the run. Measured:
#: 500 blank lines in one note took 0.84 s, 1,000 took 6.5 s and 2,000 took
#: 49 s, in a single-worker server, on every Library list that clipped it.
#: Written so no two stars sit side by side with nothing between them: that
#: adjacency is what made a failed match on a long run of spaces quadratic.
_MD_TABLE_RULE = re.compile(
    r"^(?:[ \t]*\|)?(?:[ \t]*:?-{2,}:?[ \t]*\|)+[ \t]*(?::?-+:?[ \t]*)?\r?$", re.MULTILINE
)
_MD_LIST_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+", re.MULTILINE)
_MD_WIKI_LINK = re.compile(r"\[\[#?\s*([^\]\n|]{1,300})(?:\|([^\]\n]{1,300}))?\]\]")
#: A bare pipe: the whitespace round it is folded by the `split()` below, and
#: `\s*\|\s*` was quadratic in a long run of whitespace.
_MD_TABLE_PIPE = re.compile(r"\|")
_MD_LOOSE_MARKER = re.compile(r"\*\*|__|~~|(?<!\w)\*(?=\w)|(?<=\w)\*(?!\w)")


#: How much of a note `_clip` reads, in lines up to this many characters. A
#: preview is 160 characters and every pass below only removes text, so the
#: opening few thousand always hold it, and a long document no longer costs
#: its whole length in eight regex passes per Library visit (audit
#: 2026-10-05, ARCH-11). Cut at a line end so no marker is split.
CLIP_WINDOW = 4000


#: A caption line followed by an image whose alt text is that same caption: a
#: sketch note. Kept as the caption alone, so the card does not say it twice.
_CAPTION_ECHO = re.compile(r"^([^\n!][^\n]{0,200})\n+!\[\1\]\([^)\n]{0,500}\)[ \t]*$", re.MULTILINE)


def _clip(text: str, limit: int = PREVIEW_CHARS) -> str:
    # A note's or document's `---` properties block is data about it, never
    # its opening words (GRAPH_PLAN, "After KG1 to KG9").
    text = _CAPTION_ECHO.sub(r"\1", readable_embeds(strip_properties(text or "")))
    if len(text) > CLIP_WINDOW:
        end = text.rfind("\n", 0, CLIP_WINDOW)
        text = text[: end if end > limit else CLIP_WINDOW]
    text = _MD_FENCE.sub("", _MD_TABLE_RULE.sub("", text))
    # Each line's own heading, quote or list marker goes as its kind is read,
    # and the blocks stay apart (`join_blocks`, INBOX 464): "oat milk · eggs",
    # not "oat milk eggs".
    text = join_blocks(text, strip=lambda line: _MD_LIST_MARKER.sub("", _MD_BLOCK_MARKER.sub("", line)))
    text = _MD_WIKI_LINK.sub(lambda m: (m.group(2) or m.group(1)).strip(), text)
    # An image-only note (a sketch, most often, but any note that's just a
    # pasted image works the same way) read as literal `![sketch](/media/
    # ...)` here: the graph's node labels had the identical bug and this is
    # the same fix, factored out so a third copy of it never has to happen.
    text = strip_inline_markdown(text)
    text = _MD_TABLE_PIPE.sub(" ", text)
    text = _MD_LOOSE_MARKER.sub("", text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _clip_plain(text: str, limit: int) -> str:
    """A log line's detail, clipped but never read as markdown.

    INBOX 426 (z): a settings record is ``key=value`` in Python's spelling,
    and `_clip` above strips emphasis, so the ``_find_`` in
    ``disabled_tools=['find_contradictions']`` went as italics and the
    Library printed "disabledtools=['findcontradictions']". Whitespace is
    still folded, so a multi-line detail stays one line of the feed.
    """
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


#: A pasted or dropped image lives as inline markdown in a note's own
#: content (`![alt](url)`), never as an Attachment, only a sketch's drawing
#: is stored that way. `thumb_by_entry` below only ever looks at Attachment
#: rows, so a note like that got no thumbnail at all: a sketch's card showed
#: its drawing and a pasted-image note's card showed nothing, which is the
#: exact inconsistency reported ("make sketches render the same as images").
#: Bounded, linear-scan character classes, no nested quantifiers, same
#: ReDoS-avoidance shape as every other content-scanning regex in this app.
_INLINE_IMAGE_URL = re.compile(r"!\[[^\]\n]{0,200}\]\(([^)\n\s]{1,500})\)")


def _first_inline_image_url(content: str) -> str | None:
    """The first image a note's *text* points at, if any, same URL shapes
    the note editor itself already renders inline (`isRenderableUrl` in
    notes-list.js: same-origin absolute paths or a plain `https://` link), so a
    thumbnail never appears here for something the note itself wouldn't
    have shown as a picture.
    """
    match = _INLINE_IMAGE_URL.search(content or "")
    if not match:
        return None
    url = match.group(1)
    if url.startswith("/") and not url.startswith("//"):
        return url
    if url.lower().startswith(("http://", "https://")):
        return url
    return None


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"




def _entry_kind(entry: Entry) -> str:
    """"note", "board" or "map", for one row of the entries table.

    Reported on 2026-09-09: "in the all library subtab, the mindmap I made
    called bubble tea shows as a note", while Boards and maps drew the same
    thing correctly as a map with 3 nodes. Not a slip in one view: the
    storage model shows through. MINDMAP_PLAN §4 chose option B, so a board
    *is* an `Entry` carrying `is_board`, and a mind map is a board whose
    `board_settings` JSON says `type: "map"`. This feed selected entries and
    called every one of them a note, which is true of the row and false of
    the thing, so "Everything" listed a person's maps under the wrong icon
    and the Notes chip counted them.

    Unparseable or absent settings mean a plain board, the same fallback
    `routes_whiteboard._board_settings` takes for the same reason: a board
    whose settings JSON has been corrupted is still a board.
    """
    #: One rule, on the model (`Entry.board_kind`), so the entries every
    #: other list receives say the same.
    return entry.board_kind or "note"


def _code_detail(doc) -> str:
    lines = filetypes.code_lines(doc.content)
    return f"{lines:,} line{'' if lines == 1 else 's'} · {filetypes.get(doc.file_type).label}"


def _documents(session: Session, q: str = "") -> list[dict]:
    rows = documents_repo.listing(session, _like(q) if q else None, PER_KIND_LIMIT)
    items = []
    for doc in rows:
        words = cjk.word_count(doc.content)
        studied = study_sets.marked(doc)
        #: A code file is its lines and its type, as its Documents row says (L-documents-165).
        code = not studied and filetypes.is_code(doc.file_type)
        items.append(
            {
                #: A diagram is a document of the `mmd` type (1546 D5), and a quiz or deck one Chat
                #: keeps (L-chat-285), each listed and counted apart.
                "kind": studied["kind"] if studied else "diagram" if doc.file_type == DIAGRAM_FILE_TYPE else "document",
                "id": doc.id,
                "title": doc.title or "Untitled",
                #: A quiz's card shows its questions, never the answers.
                "preview": filetypes.code_preview(doc.content, PREVIEW_CHARS) if code else _clip(study_sets.questions(doc.content) if studied else doc.content),
                "updated_at": doc.updated_at.isoformat(),
                "detail": study_sets.detail(studied) if studied else _code_detail(doc) if code else f"{words:,} word{'' if words == 1 else 's'}",
                "file_type": filetypes.normalise(doc.file_type),
                #: The words that take the quiz or deck again in Chat.
                "retake": studied.get("retake", "") if studied else None,
                # What "biggest" means for this kind. Deliberately not
                # normalised across kinds: comparing a document's words with
                # an image's bytes would be a number that sorts and means
                # nothing, so the sort is within a kind or across a mixed list
                # where the person can see what they are looking at.
                "size": words,
                "entry_id": None,
                "mime": None,
                "pinned": False,
            }
        )
    return items


def _chats(session: Session, q: str = "") -> list[dict]:
    rows = library_repo.chats(session, _like(q) if q else None, PER_KIND_LIMIT)
    items = []
    for chat in rows:
        try:
            messages = json.loads(chat.messages)
        except (ValueError, TypeError):
            # A hand-edited or truncated row costs this chat's preview, not the
            # whole Library.
            messages = []
        first_question = next(
            (m.get("content", "") for m in messages if m.get("role") == "user"), ""
        )
        turns = len(messages) // 2
        needle = q.casefold()
        #: Which message holds the words searched for (L78), so the hit opens there.
        turn = next(
            (
                at
                for at, m in enumerate(messages)
                if needle and isinstance(m, dict) and needle in str(m.get("content", "")).casefold()
            ),
            None,
        )
        items.append(
            {
                "kind": "chat",
                "turn": turn,
                "id": chat.id,
                "title": chat.title or "Untitled chat",
                # The first question, because you remember what you asked far
                # more often than what the chat ended up being called, the
                # same reasoning the conversation list already used.
                "preview": _clip(first_question),
                "updated_at": chat.updated_at.isoformat(),
                "last_at": _last_at(chat, messages),
                "detail": f"{turns} turn{'' if turns == 1 else 's'}",
                "size": turns,
                "entry_id": None,
                "mime": None,
                "pinned": bool(chat.pinned),
            }
        )
    return items


def _found_boards(session: Session, found: dict, have: set[int]) -> list[dict]:
    entries = library_found.extra_entries(session, found, have)
    thumbs = _first_image_by_entry(session, [entry.id for entry in entries])
    return [_note_item(entry, None, thumbs.get(entry.id)) for entry in entries]


def _images(rows: list, q: str = "", found: dict | None = None) -> list[dict]:
    """Attached files, images first, but not images *only*.

    §4 says "images", and a Library that showed the photo you attached and
    silently hid the PDF beside it would be lying about what it holds. The
    filter is called Files for that reason, and images are what it mostly is.
    """
    hits = (found or {}).get("attachments", {})
    items = []
    for attachment, entry in rows:
        if q and attachment.id not in hits and q.casefold() not in attachment.filename.casefold():
            continue
        # An image attachment is never a "file" here: the Images sub-tab and the note card's thumbnail
        # show it (reported twice: a sketch listed in two places, one of them wrong).
        if (attachment.mime or "").startswith("image/"):
            continue
        kind_word, own_text = library_found.file_facts(attachment, hits.get(attachment.id))
        items.append(
            {
                "kind": "file",
                "id": attachment.id,
                "title": attachment.filename,
                # The note it hangs on: an attachment with no context is a
                # filename, and the reason you kept it is the note.
                "preview": own_text or _clip(entry.content),
                "updated_at": attachment.created_at.isoformat(),
                "detail": f"{_human_size(attachment.size)} · {kind_word}",
                "size": attachment.size,
                "entry_id": entry.id,
                "mime": attachment.mime,
                "pinned": False,
            }
        )
    return items


def _archive(session: Session) -> list[dict]:
    """The recycle bin, under its honest name.

    §4 lists an "archive" and this app has no separate archive, it has a bin
    that keeps notes until it is emptied. Inventing a second concept so the
    word matches would give the user two places deleted notes might be; showing
    the bin here is the same list from the surface built for finding things.
    """
    rows = library_repo.binned_notes(session, PER_KIND_LIMIT)
    # Same reasoning as `_notes()` below: a bin card showed a sketch's
    # drawing (a real Attachment) but nothing for a pasted-image note (inline
    # markdown, no Attachment): the bin shouldn't be less consistent than
    # the live list just because it's a smaller surface.
    entry_ids = [entry.id for entry in rows]
    thumb_by_entry = _first_image_by_entry(session, entry_ids)
    items = []
    for entry in rows:
        content = entry.content or ""
        # Same fix as `_notes()` below, for the same reason: a note that wrote
        # its own heading should be titled by that heading, not by a 60-char
        # clip of the raw content, which quoted the heading into the title
        # *and* opened the preview line with it again right underneath.
        own_title = extract_title(content) if content else None
        preview_source = remove_title(content) if own_title else content
        thumb_id = thumb_by_entry.get(entry.id)
        items.append(
            {
                "kind": "archived",
                "subtype": "note",
                "id": entry.id,
                "title": own_title or (_clip(content)[:60] or "Empty note"),
                "preview": _clip(preview_source),
                "updated_at": entry.created_at.isoformat(),
                "detail": "in the bin",
                "size": len(content),
                "entry_id": entry.id,
                "mime": None,
                "pinned": False,
                "thumb_attachment_id": thumb_id,
                "thumb_url": None if thumb_id else _first_inline_image_url(content),
            }
        )
    items.extend(_other_binned(session))
    return items

def _bin_row(subtype: str, row, title: str, preview: str, noun: str, size: int, mime=None) -> dict:
    """One `_archive` item for something in the bin; the keys every kind shares."""
    return {
        "kind": "archived",
        "subtype": subtype,
        "id": row.id,
        "title": title,
        "preview": preview,
        "updated_at": row.deleted_at.isoformat(),
        "detail": f"{noun}, in the bin",
        "size": size,
        "entry_id": None,
        "mime": mime,
        "pinned": False,
        "thumb_attachment_id": None,
        "thumb_url": None,
    }


def _reading_title(reading) -> str:
    where = f"page {reading.page + 1} of " if reading.field == "page" else ""
    return f"Reading of {where}{reading.label or 'a file'}"


def _other_binned(session: Session) -> list[dict]:
    """The documents, reminders and OCR readings in the bin, as `_archive`
    lists them (each kind has its own routes; `subtype` tells them apart)."""
    from tessellate.entry import bin as other_bin

    documents, reminders = other_bin.binned(session)
    items: list[dict] = [
        _bin_row("document", doc, doc.title or "Untitled", _clip(doc.content or ""),
                 "a document", len(doc.content or ""))
        for doc in documents[:PER_KIND_LIMIT]
    ]
    items.extend(
        _bin_row("reminder", reminder, reminder.text or "Reminder", "",
                 "a reminder", len(reminder.text or ""))
        for reminder in reminders[:PER_KIND_LIMIT]
    )
    #: A deleted OCR reading too (WORLD_CLASS_PLAN 28.4 row 2), restored to
    #: the page or the file it was read from.
    items.extend(
        _bin_row("reading", reading, _reading_title(reading), _clip(reading.text or ""),
                 "a reading", len(reading.text or ""))
        for reading in reading_bin.binned(session)[:PER_KIND_LIMIT]
    )
    #: A deleted recording (WORLD_CLASS_PLAN 28.5 row 6), its audio kept
    #: until the bin is emptied.
    items.extend(
        _bin_row("recording", recording, recording.title or "Recording", "",
                 "a recording", recording.size_bytes, recording.mime)
        for recording in recordings.binned(session)[:PER_KIND_LIMIT]
    )
    return items


def _first_image_by_entry(session: Session, entry_ids: list[int]) -> dict[int, int]:
    """The first image attachment of each note, one query for the page."""
    thumb_by_entry: dict[int, int] = {}
    if entry_ids:
        thumb_rows = library_repo.first_images(session, entry_ids)
        for owner_id, attachment_id in thumb_rows:
            thumb_by_entry.setdefault(owner_id, attachment_id)
    return thumb_by_entry


def _last_at(chat: Conversation, messages: list) -> str:
    """When the chat was last spoken in: the last message's own stamp, else the row's time.
    `updated_at` also moves on a pin or a rename, so the card shows this one (L512)."""
    last = messages[-1].get("at") if messages and isinstance(messages[-1], dict) else None
    return str(last or chat.updated_at.isoformat())


def _shelved_chats(session: Session) -> list[dict]:
    items = []
    for chat in library_repo.shelved_chats(session, PER_KIND_LIMIT):
        try:
            messages = json.loads(chat.messages)
        except (ValueError, TypeError):
            messages = []
        first_question = next(
            (m.get("content", "") for m in messages if m.get("role") == "user"), ""
        )
        items.append(
            {
                "kind": "shelved",
                "subtype": "chat",
                "id": chat.id,
                "title": chat.title or "Untitled chat",
                "preview": _clip(first_question),
                "updated_at": chat.archived_at.isoformat(),
                "last_at": _last_at(chat, messages),
                "detail": "archived",
                "size": len(messages) // 2,
                "entry_id": None,
                "mime": None,
                "pinned": False,
            }
        )
    return items


def _shelved_note(entry, thumb_id: int | None) -> dict:  # noqa: ANN001
    content = entry.content or ""
    own_title = extract_title(content) if content else None
    preview_source = remove_title(content) if own_title else content
    return {
        "kind": "shelved",
        "subtype": "note",
        "id": entry.id,
        "title": own_title or (_clip(content)[:60] or "Empty note"),
        "preview": _clip(preview_source),
        "updated_at": entry.archived_at.isoformat(),
        "detail": "archived",
        "size": len(content),
        "entry_id": entry.id,
        "mime": None,
        "pinned": False,
        "thumb_attachment_id": thumb_id,
        "thumb_url": None if thumb_id else _first_inline_image_url(content),
    }


def _shelved(session: Session) -> list[dict]:
    """A real archive (BACKLOG §30b / ROADMAP Tier 3), distinct on purpose
    from `_archive()` above despite the similar name.

    `_archive()`'s own docstring records a deliberate earlier decision:
    this app has no separate archive, it has a bin, and inventing a second
    concept just to match the word "archive" would give a deleted note two
    possible homes. This is not that, `Entry.archived_at` never implies
    `is_deleted`, nothing here is bound for auto-clear or purge, and a
    shelved note stays reachable everywhere except the ordinary list and
    the Notes tab, the same "kept, out of the way" shape the bin already
    has for a genuinely different reason. Named "shelved" (`kind`, not the
    user-facing label) specifically so it cannot be confused with
    `"kind": "archived"` above at the code level, even though the two
    English words mean almost the same thing.

    Extended to chats and documents (BACKLOG §30b's own named remaining
    scope, after notes got this first): each carries a `"subtype"`, 
    `"note"`/`"chat"`/`"document"`, since `"kind": "shelved"` alone no
    longer says which unarchive route or menu the frontend should use.
    """
    rows = library_repo.shelved_notes(session, PER_KIND_LIMIT)
    # Same reasoning as `_notes()`/`_archive()`: this shouldn't be less
    # consistent about sketch vs. pasted-image thumbnails than either.
    entry_ids = [entry.id for entry in rows]
    thumb_by_entry = _first_image_by_entry(session, entry_ids)
    items = [_shelved_note(entry, thumb_by_entry.get(entry.id)) for entry in rows]
    items.extend(_shelved_chats(session))
    items.extend(
        {
            "kind": "shelved",
            "subtype": "document",
            "id": doc.id,
            "title": doc.title or "Untitled",
            "preview": _clip(doc.content),
            "updated_at": doc.archived_at.isoformat(),
            "detail": "archived",
            "size": cjk.word_count(doc.content),
            "entry_id": None,
            "mime": None,
            "pinned": False,
        }
        for doc in documents_repo.shelved(session, PER_KIND_LIMIT)
    )
    return items


def _note_item(entry, category: str | None, thumb_id: int | None) -> dict:  # noqa: ANN001
    private = bool(getattr(entry, "is_private", False))
    text = "" if private else (entry.content or "")
    # A note that gave itself a heading, Capture's "Optional title"
    # field, or an AI-generated title, is titled by that heading,
    # verbatim. The old title was a 60-character clip of the raw
    # content instead, which (for a titled note) quoted the heading
    # *and* however many words of the body fit in what was left, then
    # the preview line underneath opened with the same heading text
    # again: a note titled "Car insurance renewal" read as "Car
    # insurance renewal Renew the car..." over "Car insurance renewal
    # Renew the car insurance before...". Titleless notes are
    # unaffected: `extract_title` returns None for them, same fallback
    # as before.
    own_title = extract_title(text) if text else None
    preview_source = remove_title(text) if own_title else text
    return {
        "kind": _entry_kind(entry),
        "id": entry.id,
        "title": own_title or ((_clip(text)[:60] if text else "Private note") or "Empty note"),
        "preview": "" if private else _clip(preview_source, NOTE_PREVIEW_CHARS),
        "updated_at": entry.created_at.isoformat(),
        "detail": category or "Uncategorised",
        "size": len(text),
        "entry_id": entry.id,
        "mime": None,
        "pinned": bool(entry.pinned),
        "private": private,
        # A meeting note is tagged "meeting" at the point it's saved
        # (saveMeetingNote in app.js): this is what lets the
        # toolbar's "Meetings only" toggle filter for real, rather
        # than the earlier "Meeting Notes" sub-tab's `tag:meeting`
        # in the search box, which matched nothing: this endpoint
        # never sent tags at all, so it always showed an empty grid.
        "tags": shown_tags(entry),
        # Never for a private note, hiding the text but showing a
        # thumbnail of what it's a photo of would be the same
        # encryption bypass showing the preview text would be.
        "thumb_attachment_id": None if private else thumb_id,
        # The other half of the same picture: a note whose image was
        # pasted or dropped in (inline markdown, no Attachment row)
        # rather than drawn (a sketch, an Attachment), only checked
        # once there's no Attachment thumbnail, so a sketch that also
        # happens to mention `![...]() ` in its caption still shows
        # its own drawing, not whatever the caption points at.
        "thumb_url": (
            None
            if private or thumb_id
            else _first_inline_image_url(text)
        ),
    }


def _notes(session: Session, q: str = "") -> list[dict]:
    """Your live notes.

    The Notes tab is where you *work with* them; this is where you manage them
    - the same distinction the Library draws everywhere else. It is what makes
    the bulk controls mean anything: selecting nine notes and retagging them is
    a management act, and there was nowhere in the app to do it across kinds.

    Private notes appear as a *count* and never as content: hiding them
    entirely would make the Library quietly disagree with the notebook's own
    total, and showing their text would defeat the encryption.
    """
    rows = library_repo.notes(session, _like(q) if q else None, PER_KIND_LIMIT)
    # A sketch is a note whose actual content is an Attachment, not text, the
    # caption is all `preview` had to show, which is why a sketch card in the
    # Library read as a bare title with nothing under it. One bulk query for
    # every image attachment on this page of notes, first-per-note kept, so
    # showing a thumbnail costs one extra query total rather than one per
    # note.
    entry_ids = [entry.id for entry, _ in rows]
    thumb_by_entry = _first_image_by_entry(session, entry_ids)
    return [_note_item(entry, category, thumb_by_entry.get(entry.id)) for entry, category in rows]


#: How many notes are read for their highlights in one request. The marks are
#: text (`entry/highlights.py`), so this is a scan of note bodies, bounded the
#: way every other kind here is; newest first, so the passages a person marked
#: lately are the ones that are always there.
HIGHLIGHT_NOTES_SCANNED = 400
#: How long a passage may be on its card. A highlight is one line by
#: definition; this only guards against a mark wrapped round a paragraph.
HIGHLIGHT_CLIP = 220


def _highlights(session: Session, q: str = "") -> list[dict]:
    """The passages you marked, each with the note it came from (BACKLOG 109.4).

    No table: a highlight is `==words==` in a note's text, so this reads the
    text of the notes whose text has one. A private note's text is ciphertext
    and is never read; a draft or a binned note is not part of the notebook
    here. One item per passage, `entry_id` pointing at its note, which is what
    pressing the card opens.
    """
    rows = library_repo.notes_with_marks(session, HIGHLIGHT_NOTES_SCANNED)
    wanted = q.lower()
    items: list[dict] = []
    for entry in rows:
        text = entry.content or ""
        own_title = extract_title(text)
        source = own_title or (_clip(text)[:60] or "Untitled note")
        for passage in note_highlights.passages(text):
            if wanted and wanted not in passage.lower() and wanted not in (own_title or "").lower():
                continue
            items.append(
                {
                    "kind": "highlight",
                    "id": len(items) + 1,
                    "title": passage if len(passage) <= HIGHLIGHT_CLIP else passage[: HIGHLIGHT_CLIP - 1] + "…",
                    "preview": "",
                    "updated_at": entry.created_at.isoformat(),
                    "detail": f"in {source}",
                    "size": len(passage),
                    "entry_id": entry.id,
                    "mime": None,
                    "pinned": False,
                }
            )
            if len(items) >= PER_KIND_LIMIT:
                return items
    return items


#: What the audit log's verbs mean to a person. The raw values are the app's
#: own vocabulary ("queried", "purged") and reading them back is how a log
#: becomes something only its author can use.
_ACTION_WORDS = {
    "created": "Created",
    "edited": "Edited",
    "deleted": "Moved to the bin",
    "restored": "Restored",
    "purged": "Deleted for good",
    "queried": "Asked",
    "linked": "Linked",
    "unlinked": "Unlinked",
    "pinned": "Pinned",
    "renamed": "Renamed",
    "merged": "Merged",
    "decrypted": "Viewed (decrypted)",
    #: The Ask again row's own marks (routes_chat `_recent_questions`).
    "forgot": "Forgot a question asked in",
    "cleared": "Cleared the questions asked in",
    #: Undo of either: the mark no longer counts (INBOX 898).
    "remembered": "Brought back a question asked in",
    #: Atlas showing the way round the app (routes_screen_acts.py): "Atlas showed a place in the app".
    "ai_screen": "Atlas showed",
}

#: What the log's *nouns* are called, article included.
#:
#: The first version glued the verb to the raw `entity_type` and produced
#: "Edited a preferences" and "Unlocked a user". A record of what you did that
#: is written in the schema's vocabulary is a record only its author can read,
#: which is the same reason the verbs above are translated, and getting it
#: half right is arguably worse, because it reads as a bug rather than as
#: jargon. The article lives in the phrase so uncountable things can simply not
#: have one, and an unknown type falls back to itself with no article rather
#: than to broken grammar.
_ENTITY_WORDS = {
    "entry": "a note",
    #: A saved element, shape or template in the board library.
    "library_item": "a library item",
    "space": "a space",
    #: A set of notes gathered by hand (routes_groups.py, L-world-class-172).
    "group": "a group",
    "category": "a category",
    "document": "a document",
    "conversation": "a chat",
    "chat": "a chat",
    #: routes_chat.py's AGENT_SURFACE. A turn that could reach for a tool is
    #: logged apart from a plain question so the "Ask again" chips only offer
    #: back things worth asking again; the log itself still keeps both, and
    #: this is what stops the new one reading as "Asked a agent".
    "agent": "the agent",
    "reminder": "a reminder",
    "skill": "a skill",
    "tag": "a tag",
    "attachment": "a file",
    "preferences": "your settings",
    "user": "the notebook",
    "recycle_bin": "the bin",
    #: The boards' and the rest of the app's own types, which reached the
    #: README's Activity shot as "Edited whiteboard_object" (INBOX 431 (g));
    #: `tests/test_library.py` now fails on a logged type with no phrase.
    "board": "a board",
    "whiteboard_object": "a board item",
    "whiteboard_node": "a board item",
    "whiteboard_sketch": "a drawing on a board",
    "bookmark": "a bookmark",
    #: routes_recordings.py (Brief 80) logs created, binned, restored and transcribed.
    "recording": "a recording",
    "model": "a model",
    "data": "your notebook's data",
    "vault": "your private notes",
    "voice": "a recording",
    "embeddings": "the search index",
    #: Atlas walking the app on screen (routes_screen_acts.py): each step is a place it opened.
    "screen": "a place in the app",
}


def _drafts(session: Session) -> list[dict]:
    """Unfinished notes, as their own kind.

    Drafts are *deliberately* absent from `_notes()`, an unfinished draft
    showing up as a first-class card in the Library was reported and fixed,
    and that exclusion is load-bearing (see the comment on that query). So
    surfacing them here is a separate collector rather than a relaxed filter:
    they get `kind: "draft"`, which means the Drafts chip can find them while
    "Everything" still does not show them, exactly as before.

    This replaces the Library's former Drafts *sub-tab*. A draft is a state a
    note is in, not a different kind of object, so it belongs in the filter
    row beside Notes and Documents rather than in a tab of its own.
    """
    rows = library_repo.drafts(session, PER_KIND_LIMIT)

    items = []
    for entry, category in rows:
        private = bool(getattr(entry, "is_private", False))
        text = "" if private else (entry.content or "")
        own_title = extract_title(text) if text else None
        preview_source = remove_title(text) if own_title else text
        items.append(
            {
                "kind": "draft",
                "id": entry.id,
                "title": own_title
                or ((_clip(text)[:60] if text else "Private note") or "Empty draft"),
                "preview": "" if private else _clip(preview_source, NOTE_PREVIEW_CHARS),
                "updated_at": entry.created_at.isoformat(),
                "detail": category or "Uncategorised",
                "size": len(text),
            }
        )
    return items


def _activity(session: Session, q: str = "") -> list[dict]:
    """What you did, as a kind rather than as a panel.

    It was behind a button in the Notes sidebar, which is a strange place for a
    record of everything you did *anywhere*, and a list of things you did is
    the same shape as a list of things you made, so it costs one entry in this
    function rather than a surface of its own.

    **The columns it shows, the query and the space** (audit 2026-10-05,
    ARCH-24, ARCH-05): it loaded whole rows, each `payload` a whole note, 200
    of them to print a verb; it ignored `q` (every other kind here honours
    it); and the audit log has no space, so "personal" listed what was done
    in "work". A row about a note now follows that note's space, the way the
    space hook narrows every other read; a row about anything else is the
    notebook's and shows in every space.
    """
    hidden_now = question_seal.hiding_among(session, rows := library_repo.activity(session, q, PER_KIND_LIMIT))
    items = []
    for row in rows:
        word = _ACTION_WORDS.get(row.action, row.action.capitalize())
        thing = _ENTITY_WORDS.get(row.entity_type, row.entity_type)
        items.append(
            {
                "kind": "activity",
                "id": row.id,
                "title": f"{word} {thing}",
                "preview": _clip_plain(question_seal.shown(row.action, row.detail, hidden_now) or "", ACTIVITY_DETAIL_CHARS),
                "updated_at": row.created_at.isoformat(),
                "detail": thing,
                # An event has no size. Its recency is the only ordering that
                # means anything, and "biggest first" falls back to it.
                "size": 0,
                "entry_id": row.entity_id if row.entity_type == "entry" else None,
                "mime": None,
                "pinned": False,
            }
        )
    return items


def _tags(session: Session) -> list[dict]:
    """Tags, with how many notes carry each.

    A tag manager is a finding surface behind a sidebar button, which is the
    exact description of everything else that moved here. Renaming and merging
    still happen through /tags, this is the list, not a second implementation.

    Capped at PER_KIND_LIMIT, the same bound every other kind section in
    this file already carries, this was the one exception, left uncapped
    when `tags_repo.counts` was made cheap (§86, a cache keyed by notebook
    fingerprint), which fixed the *cost* of computing the dict but not the
    length of what this endpoint sent to the browser. `all_tags()` is
    already most-used-first, so the slice keeps the tags anyone is actually
    likely to be finding by. `GET /tags` (routes_tags.py): the Tag
    Manager's own listing, not this finder, is deliberately left
    uncapped: its job is renaming or deleting *any* tag, including a
    rarely-used one that a length cap here would hide from it entirely.
    """
    counts = list(tags_repo.counts(session).items())[:PER_KIND_LIMIT]
    return [
        {
            "kind": "tag",
            "id": index,
            "title": name,
            "preview": "",
            # Tags have no timestamp of their own. The list is sorted by use,
            # and this keeps "newest first" from shuffling it into nonsense.
            "updated_at": "",
            "detail": f"{count} note{'' if count == 1 else 's'}",
            "size": count,
            "entry_id": None,
            "mime": None,
            "pinned": False,
        }
        for index, (name, count) in enumerate(counts)
    ]


def _overview(session: Session, items: list[dict]) -> dict:
    """The state of the notebook, in the numbers a management screen opens with.

    Derived from the list that was just built wherever possible, so the panel
    and the grid can never disagree, a header saying "12 documents" above a
    grid showing 11 is worse than no header.
    """
    kinds: dict[str, int] = {}
    for item in items:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
    stored = sum(item["size"] for item in items if item["kind"] == "file")
    private = sum(1 for item in items if item.get("private"))
    return {
        "notes": kinds.get("note", 0),
        "private_notes": private,
        "documents": kinds.get("document", 0),
        "chats": kinds.get("chat", 0),
        "files": kinds.get("file", 0),
        "tags": kinds.get("tag", 0),
        "binned": kinds.get("archived", 0),
        "shelved": kinds.get("shelved", 0),
        "attachment_bytes": stored,
        "attachment_size": _human_size(stored),
        "words": sum(
            item["size"] for item in items if item["kind"] == "document"
        ),
    }


def _totals(session: Session) -> dict[str, int]:
    """The real size of the kinds that grow past a page: live notes,
    documents and chats. Everything else stays well under PER_KIND_LIMIT in
    any notebook this app has seen, and is counted from the page as before."""
    diagrams = documents_repo.count(session, DIAGRAM_FILE_TYPE)
    return {
        "note": library_repo.live_note_count(session),
        "document": documents_repo.count(session) - diagrams - study_sets.count(session),
        "diagram": diagrams,
        "chat": library_repo.chat_count(session),
    }


@router.get("/library")
def library(
    session: Session = Depends(get_session),
    q: str = Query("", max_length=200),
) -> dict:
    """Everything you made, newest first within each kind.

    One call for eight kinds, because the Library is now the app's management
    screen rather than a browser for two lists: a client assembling this from
    eight endpoints would fire eight requests to paint one page and would still
    miss the ninth kind the next person adds.

    `counts` is sent alongside rather than left for the client to derive: the
    filter chips show them, and a chip reading "Files 0" is a useful thing to
    see *before* pressing it. `overview` is the same argument one level up.
    """
    q = q.strip()
    found = library_found.hits_by_source(session, q)  # L-general-178: one engine for what LIKE cannot read
    files = library_repo.attached_files(session, PER_KIND_LIMIT, found.get("attachment_images", {}) if q else ())
    notes = _notes(session, q)
    items = (
        notes
        + _found_boards(session, found, {item["id"] for item in notes})
        + _highlights(session, q)
        + _documents(session, q)
        + _chats(session, q)
        + _images(files, q, found)
        + library_found.pictures(session, q, found, files)
        + library_found.recordings(session, found)
        + library_found.links(session, found)
        + [tag for tag in _tags(session) if not q or q.casefold() in str(tag["title"]).casefold()]
        + _archive(session)
        + _shelved(session)
        + _drafts(session)
        + _activity(session, q)
    )
    counts: dict[str, int] = {}
    for item in items:
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    # The chips and the overview say how many there are, not how many came
    # back: with 400 notes the Notes chip read "Notes 198" (INBOX 424). A kind
    # with more than a page is named in `truncated`, so the client knows its
    # own filter cannot see everything and asks here with `?q=` instead.
    totals = _totals(session)
    truncated = {kind: n for kind, n in totals.items() if n > PER_KIND_LIMIT}
    counts.update({kind: n for kind, n in totals.items() if n or kind in counts})
    overview = _overview(session, items)
    overview.update(notes=totals["note"], documents=totals["document"], chats=totals["chat"])
    return {
        "items": items,
        "counts": counts,
        "overview": overview,
        "truncated": truncated,
    }


@router.post("/bin/{kind}/{item_id}/restore")
def restore_from_bin(kind: str, item_id: int, session: Session = Depends(get_session)) -> dict:
    """The Library bin's one Restore (audit 1031 row 2a): every kind the bin
    lists comes back through `repo/content.restore`, so a new kind is an
    adapter row, not a route here and a branch in `binRoutes`. `restored` is
    False for a row that was already live."""
    row, restored = content_repo.restore(session, kind, item_id)
    session.commit()
    return {"kind": kind, "id": row.id, "restored": restored}
