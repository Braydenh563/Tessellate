"""An entry as the API answers it: the `EntryOut` every notes route returns.

Shaping the response model is the route layer's job, so this lives under
`api/` and the services (`entry/capture.py`, `entry/listing.py`,
`entry/editing.py`) never build one (L-world-class-632). `to_out` reads one
note; `to_out_bulk` shapes a whole list page in a fixed number of queries.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.ai import adapt_feeds, composer_gist, filing_certainty, one_tick
from tessellate.core import note_words
from tessellate.api import moved_out
from tessellate.core.content_hash import content_hash
from tessellate.entry.schemas import (
    AttachmentOut,
    DocumentRefOut,
    EntryDateOut,
    EntryOut,
    LinkOut,
    SimilarOut,
)
from tessellate.entry import filing_offer, manager, manager_links, manager_purge, manager_text, provenance, tag_reasons, tag_suggestions
from tessellate.entry import properties as note_properties
from tessellate.entry.holds import holds
from tessellate.entry import service as entry_service
from tessellate.repo import memberships, relation_types, uploads as uploads_repo


def _paced_tags(offered: list[str]) -> list[str]:
    """As many suggested tags as the learned pace allows (never under one)."""
    return offered[: adapt_feeds.limit("tag", len(offered))] if len(offered) > 1 else offered


def to_out(
    session: Session,
    entry,  # noqa: ANN001
    filed_by: str | None = None,
    similar: SimilarOut | None = None,
    *,
    category_name: str | None = None,
    dates: list | None = None,
    documents: list | None = None,
    links: list | None = None,
    attachments: list | None = None,
    transcribed: bool | None = None,
    member: tuple[list[str], list[str]] | None = None,
    live_offers: set[int] | None = None,
    done: dict[int, list[str]] | None = None,
    sketches: set[str] | None = None,
    moved: list[dict] | None = None,
) -> EntryOut:
    # Decrypted here if private and the vault is open, every read of a
    # note's text goes through this one helper.
    #
    # The four `category_name`/`dates`/`documents`/`links` overrides let a
    # list endpoint pass in pre-fetched, bulk-queried values instead of this
    # function issuing one query per entry per field (ROADMAP.md #0 priority,
    # item 1: `GET /entries` was doing exactly that). Single-entry callers
    # (create/update/get) pass none of them and keep the original per-entry
    # queries below, unchanged.
    content = manager_text.readable_content(entry)
    resolved_dates = manager.entry_dates(session, entry) if dates is None else dates
    resolved_documents = (
        manager.documents_for_entry(session, entry) if documents is None else documents
    )
    resolved_links = manager_links.links_for_entry(session, entry) if links is None else links
    resolved_attachments = (
        manager_purge.attachments_for(session, entry) if attachments is None else attachments
    )
    #: Where the note came from (`entry/provenance.py`); the audio check is one query unless a list pre-fetched it.
    source_kind, source_label = provenance.source_kind(
        getattr(entry, "source_url", None),
        getattr(entry, "source_path", None),
        bool(provenance.transcribed_ids(session, [entry.id])) if transcribed is None and entry.id else bool(transcribed),
        provenance.origin_label(session, getattr(entry, "origin_document_id", None)),
    )
    also_in, in_groups = member if member is not None else memberships.for_one(session, entry)
    made_links = link_outs(session, entry, resolved_links)
    return EntryOut(
        id=entry.id,
        content=content,
        content_hash=content_hash(content),
        title=manager_text.extract_title(content),
        #: KG4: what the note's `---` block says, and its type.
        properties=(props := note_properties.split(content)[0]),
        note_type=note_properties.note_type(props),
        category=(
            manager.category_name_for(session, entry) if category_name is None else category_name
        ),
        also_in=also_in,
        groups=in_groups,
        tags=manager.shown_tags(entry),
        ai_confidence=filing_certainty.shown(
            entry.ai_confidence, user_filed=bool(getattr(entry, "user_filed", False))
        ),
        filing_check=manager.needs_check(entry),
        done_jobs=one_tick.done_in(session, entry, done),
        tag_suggest_off=bool(getattr(entry, "tag_suggest_off", False)),
        suggested_tags=(offered := _paced_tags(tag_suggestions.open_suggestions(entry))),
        suggested_tag_reasons=tag_reasons.reasons(content, offered),
        #: Never a private note's: derived from its text, as its suggestions
        #: are (tests/test_private_suggested_tags.py).
        discarded_tags=[] if getattr(entry, "is_private", False) else tag_suggestions.json_tags(getattr(entry, "discarded_tags", "[]")),
        access_count=entry.access_count,
        last_opened_at=getattr(entry, "last_opened_at", None),
        edited_at=getattr(entry, "edited_at", None),
        parent_id=entry.parent_id,
        pinned=entry.pinned,
        pinned_context=bool(entry.pinned_context),
        colour=getattr(entry, "colour", None),
        user_filed=entry.user_filed,
        is_private=bool(getattr(entry, "is_private", False)),
        is_draft=bool(getattr(entry, "is_draft", False)),
        source_url=getattr(entry, "source_url", None),
        source_title=getattr(entry, "source_title", None),
        source_path=getattr(entry, "source_path", "") or "",
        source_kind=source_kind,
        source_label=source_label,
        is_board=bool(getattr(entry, "is_board", False)),
        board_kind=getattr(entry, "board_kind", None),
        #: The row's kind beside a document's or a recording's in Matching records (None for a note).
        kind=getattr(entry, "board_kind", None),
        map_topic=bool(getattr(entry, "map_topic", False)),
        workspace_id=getattr(entry, "workspace_id", "default") or "default",
        created_at=entry.created_at,
        deleted_at=entry.deleted_at if entry.is_deleted else None,
        archived_at=entry.archived_at,
        dates=date_outs(resolved_dates),
        documents=[
            DocumentRefOut(id=doc.id, title=doc.title) for doc in resolved_documents
        ],
        links=made_links,
        attachments=attachment_outs(resolved_attachments),
        holds=_held(session, entry, content, resolved_attachments, sketches),
        filed_by=filed_by,
        filing_state=getattr(entry, "filing_state", "done") or "done",
        similar=similar,
        filing_offer=_offer(session, entry, made_links, live_offers),
        moved=moved_out.of_note(session, entry.id, moved),
    )


def _offer(session: Session, entry, made_links: list[LinkOut], live: set[int] | None) -> dict | None:  # noqa: ANN001
    """The filing offer as the card shows it (`filing_offer.shown`), None when it offers nothing."""
    if not (getattr(entry, "filing_offer", "") or ""):
        return None
    linked = {link.entry_id for link in made_links}
    shown = filing_offer.shown(session, entry, linked, live)
    return shown if shown["title"] or shown["links"] else None


def date_outs(dates: list) -> list[EntryDateOut]:
    return [
        EntryDateOut(
            phrase=d.phrase,
            at=d.at.date(),
            precision=d.precision,
            time=d.at.strftime("%H:%M") if d.precision == "minute" else None,
        )
        for d in dates
    ]


def link_outs(session: Session, entry, links: list) -> list[LinkOut]:  # noqa: ANN001
    return [
        LinkOut(
            link_id=link.id,
            entry_id=other.id,
            preview=entry_service.connection_label(other, 60),
            reason=link.reason,
            reason_confidence=link.reason_confidence,
            # The one fact the merged list could never carry. See
            # `LinkOut.direction`.
            direction="out" if link.source_entry_id == entry.id else "in",
            link_type=link.link_type,
            link_label=manager_links.relation_label(
                relation_types.kinds(session), link.link_type, link.source_entry_id == entry.id
            ),
            props=link.props,
            space_name=entry_service.other_space_name(session, entry, other),
        )
        for link, other in links
    ]


def _held(session: Session, entry, content: str, attachments: list, sketches: set[str] | None) -> str:  # noqa: ANN001
    """What the note holds besides words. Never a private note's: it is read from its text."""
    if getattr(entry, "is_private", False):
        return ""
    return holds(content, attachments, uploads_repo.sketches_shown(session, [content]) if sketches is None else sketches)


def attachment_outs(attachments: list) -> list[AttachmentOut]:
    return [
        AttachmentOut(
            id=a.id,
            filename=a.filename,
            size=a.size,
            is_image=a.mime.startswith("image/"),
            created_at=a.created_at.isoformat() if a.created_at else "",
        )
        for a in attachments
    ]


def to_out_bulk(session: Session, entries: list, light: bool = False) -> list[EntryOut]:
    """`to_out` for a whole list-endpoint page in a fixed number of queries
    instead of ~4 per entry (ROADMAP.md #0 priority, item 1). `light` leaves
    each row's links and filing offer out, with `links_total` and `trimmed`
    to say so."""
    ids = [e.id for e in entries]
    category_names = manager.bulk_category_names(session, entries)
    dates_by_id = manager.entry_dates_bulk(session, ids)
    documents_by_id = manager.documents_for_entries_bulk(session, ids)
    links_by_id = manager.links_for_entries_bulk(session, ids)
    attachments_by_id = manager_purge.attachments_for_entries_bulk(session, ids)
    heard = provenance.transcribed_ids(session, ids)
    also_in, in_groups = memberships.bulk(session, entries)
    live_offers = set() if light else filing_offer.live_ids(session, entries)
    done = one_tick.done_sentences(session, entries)
    #: A private note's text is ciphertext here, so it names no picture.
    sketches = uploads_repo.sketches_shown(session, (e.content for e in entries))
    moved = moved_out.for_notes(session, ids)
    rows = [
        to_out(
            session,
            e,
            category_name=category_names.get(e.category_id, manager.UNCATEGORISED),
            dates=dates_by_id.get(e.id, []),
            documents=documents_by_id.get(e.id, []),
            links=[] if light else links_by_id.get(e.id, []),
            attachments=attachments_by_id.get(e.id, []),
            transcribed=e.id in heard,
            member=(also_in.get(e.id, []), in_groups.get(e.id, [])),
            live_offers=live_offers,
            done=done,
            sketches=sketches,
            moved=moved.get(e.id, []),
        )
        for e in entries
    ]
    if light:
        for row, e in zip(rows, entries, strict=True):
            _lighten(row, len(links_by_id.get(e.id, [])), filing_offer.waiting(e))
    return rows


def _lighten(row: EntryOut, links: int, offer: bool) -> None:
    """A row of the list's background pages: how many links it has, and that something was left out. The card that
    is drawn reads the row whole (`?ids=`)."""
    row.filing_offer = None
    if links or offer:
        row.links_total, row.trimmed = links, True


_TASK_OPEN = task_line.OPEN_TASK


_TASK_DONE = task_line.DONE_TASK


#: The list's own `[[wiki link]]` test (`matchesSearch`, `is:linked`), for the part of a note past the preview.
_WIKI_LINK = re.compile(r"\[\[[^\]\n]{1,120}\]\]")


_FENCE = re.compile(r"^[ \t]*(?:```|~~~)")


_ATX = re.compile(r"^#{1,6}[ \t]+\S")


#: A numbered line, as Follow along reads one (`noteIsMeeting.steps`, note-cards-late.js).
#: A step's own line, not a numbered line inside one: Follow along reads those as part of their step.
_STEP = re.compile(r"^ ?\d{1,3}[.)][ \t]+\S")


def _line_counts(text: str) -> tuple[int, int]:
    """`#` headings and numbered lines outside code fences, as the card's outline (`mdTocEntries`) and its steps chip
    count them."""
    fenced, headings, steps = False, 0, 0
    for line in text.split("\n"):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            headings += bool(_ATX.match(line))
            steps += bool(_STEP.match(line))
    return headings, steps


#: The longest half word a preview backs up over. Past it the "word" is a link or a line of code, and backing up
#: dropped all of it: a note of one word and a long link previewed as that one word.
_HALF_WORD = 40


def _cut_at_a_word(cut: str) -> str:
    """`cut` without the half word it ends in, when that half word is short."""
    head = (cut.rsplit(None, 1) or [""])[0]
    return (head if len(cut) - len(head) <= _HALF_WORD else cut).rstrip()


def previewed(rows: list[EntryOut], preview: int, whole_upto: int = 0) -> list[EntryOut]:
    """`rows` with each note's text cut to `preview` characters (0 keeps it
    whole), at the last space before the cut when that drops only a half word, and
    `content_truncated` set so a caller knows it holds a part. `content_hash`
    stays the whole text's, so a save is still checked against the note as it
    is. A list that draws a row's first lines never needs the rest (BK10). A
    note of at most `whole_upto` characters is not cut: a card with room for it
    would read it at once and change height under the pointer (L-general-6362)."""
    if not preview:
        return rows
    for row in rows:
        #: The numbers a list draws from the whole text (the dashboard's words and open tasks), counted before the cut.
        row.word_count = note_words.count(row.content)
        boxed = "]" in row.content  # most notes have no box, and the search for one is not free
        row.tasks_open = len(_TASK_OPEN.findall(row.content)) if boxed else 0
        row.tasks_done = len(_TASK_DONE.findall(row.content)) if boxed else 0
        row.wiki_linked = bool(_WIKI_LINK.search(row.content))
        row.heading_count, row.step_count = _line_counts(row.content)
        row.gist = "" if row.is_private else composer_gist.gist(row.content)
        #: A meeting's card reads its sections from the whole text (`meetingGlance`), so a meeting is sent whole. So is
        #: a private note: the index never reads one, so the list's filter box matches it on the text the list holds
        #: (INBOX 1525 review). Locked, its text is the short placeholder anyway.
        whole = row.is_private or "meeting" in {v.lower() for v in row.properties.get("type", [])}
        if len(row.content) > max(preview, whole_upto) and not whole:
            row.content = _cut_at_a_word(row.content[:preview])
            row.content_truncated = True
    return rows


def similar_out(found: tuple | None) -> SimilarOut | None:
    """The near-duplicate warning (`filing_background.near_duplicate`'s entry and score) as the API says it."""
    if found is None:
        return None
    other, score = found
    return SimilarOut(id=other.id, preview=manager_text.preview(other.content), similarity=round(score, 2))
