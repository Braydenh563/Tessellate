"""What a `[[name]]` means when the thing changes or is not there: a rename's
rewrite (notes, boards, maps, documents), its Undo, and a missing target's explanation.

A rewrite edits people's own words, so it is narrow: a link changes only where the
screen read it as the renamed item, never inside code, never to carry a private name
out of its private place, never to a name a link cannot mean; and all of it or none."""

from __future__ import annotations

import json
import re
from collections.abc import Callable

from sqlalchemy.orm import Session

from tessellate.core import events, vault
from tessellate.core.database import Document, utcnow
from tessellate.entry import manager, manager_wiki, private_space
from tessellate.entry.manager_text import plain_label, readable_content
from tessellate.repo import documents as documents_repo
from tessellate.repo import notes as notes_repo
from tessellate.repo import references as references_repo
from tessellate.repo.references import like_part

#: The order a name is read in, by where it is written: documents-embeds.js
#: `docResolveWikiTarget` in a document, notes-list.js `resolveWikiTarget` in a note.
_ORDER = {"note": ("board", "note", "document"), "document": ("document", "board", "note")}

#: Fenced blocks and inline code are shown as typed, so they stay as typed.
_CODE = (
    r"^[ \t]{0,3}(?P<fence>`{3,}|~{3,})[\s\S]*?(?:^[ \t]{0,3}(?P=fence)[`~]*[ \t]*$|\Z)"
    r"|(?<!`)(?P<tick>`+)(?!`)(?:(?!\n[ \t]*\n)[\s\S])+?(?<!`)(?P=tick)(?!`)"
)


def writable_name(name: str) -> bool:
    """Whether `[[name]]` can mean exactly this name."""
    return 0 < len(name) <= 120 and not any(mark in name for mark in "[]|#\n")


def _kind(item) -> str:  # noqa: ANN001  # an Entry or a Document
    if isinstance(item, Document):
        return "document"
    return "board" if item.is_board else "note"


def _sealed(session: Session, item) -> bool:  # noqa: ANN001
    return bool(item.is_private) or private_space.is_private_space(session, item.workspace_id)


def _answering(session: Session, name: str) -> set[tuple[str, int]]:
    """(kind, id) of every readable item called exactly `name`."""
    wanted = name.strip().lower()
    rows = references_repo.entries_holding(session, f"%{like_part(wanted)}%")
    found = {(_kind(row), row.id) for row in rows if manager_wiki.wiki_opening(row.content) == wanted}
    return found | {("document", row.id) for row in documents_repo.titled(session, wanted)}


def _others(found: set[tuple[str, int]], item) -> list[str]:  # noqa: ANN001
    """The kinds of `found` that are not `item` (notes and documents number apart)."""
    mine = isinstance(item, Document)
    return [kind for kind, item_id in found if not (item_id == item.id and (kind == "document") == mine)]


def _swapper(session: Session, old: str, new: str) -> Callable[[str], str]:
    """A text with its `[[old]]` links renamed: alias and `#part` kept, code and
    a longer name that only starts the same (`[[C# tips]]`) left alone."""
    pattern = re.compile(
        _CODE + r"|\[\[\s*" + re.escape(old) + r"\s*(?=(?P<part>(?:#[^|\[\]\n]*)?)(?:\||\]\]))",
        re.IGNORECASE | re.MULTILINE,
    )

    def swap(match: re.Match) -> str:
        part = match.group("part")
        if part is None:  # code
            return match.group(0)
        if part and not part.startswith("#^") and (not part[1:2].strip() or _answering(session, old + part)):
            return match.group(0)
        return f"[[{new}"

    return lambda text: pattern.sub(swap, text or "")


def _private_holders(session: Session, links: Callable[[str], bool], item) -> int | None:  # noqa: ANN001
    """How many private notes and documents write the name, or None while they are locked."""
    if vault.key() is None:
        return None if references_repo.has_private(session) or documents_repo.has_private(session) else 0
    mine = isinstance(item, Document)
    notes = [row for row in references_repo.sealed_entries(session) if mine or row.id != item.id]
    documents = [row for row in documents_repo.sealed(session) if not mine or row.id != item.id]
    return sum(links(readable_content(row)) for row in notes) + sum(links(row.content) for row in documents)


def _strings(value):  # noqa: ANN001, ANN202
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for part in value.values() if isinstance(value, dict) else value:
            yield from _strings(part)


def _holding(session: Session, links: Callable[[str], bool], old: str, item) -> tuple[list, list, bool]:  # noqa: ANN001
    """The notes and documents whose `[[old]]` was read as `item`, and whether any note's could be."""
    like, others, mine = f"%[[%{like_part(old)}%", _others(_answering(session, old), item), isinstance(item, Document)
    #: Only where the name was this item's to begin with.
    ours = {
        where: all(order.index(other) > order.index(_kind(item)) for other in others)
        for where, order in _ORDER.items()
    }
    rows = references_repo.entries_holding(session, like) if ours["note"] else []
    notes = [row for row in rows if (mine or row.id != item.id) and links(row.content)]
    rows = documents_repo.writing(session, like) if ours["document"] else []
    documents = [row for row in rows if (not mine or row.id != item.id) and links(row.content)]
    return notes, documents, ours["note"]


def _boxes(session: Session, links: Callable[[str], bool]) -> int:
    """How many board text boxes write the name."""
    return sum(
        any(links(text) for text in _strings(json.loads(data or "{}")))
        for data in references_repo.board_objects(session)
        if "[[" in (data or "")
    )


def _blocked(session: Session, new: str, item) -> str | None:  # noqa: ANN001
    """Why nothing may be rewritten to `new`, or None."""
    if _sealed(session, item):
        return "private"
    if not writable_name(new):
        return "unwritable"
    return "taken" if _others(_answering(session, new), item) else None


def _plan(session: Session, old: str, new: str, item) -> dict:  # noqa: ANN001
    """What renaming `item` from `old` to `new` would touch, and what it would not."""
    swap = _swapper(session, old, new)

    def links(text: str) -> bool:
        return swap(text) != (text or "")

    notes, documents, in_notes = _holding(session, links, old, item)
    return {
        "swap": swap,
        "notes": notes,
        "documents": documents,
        "boxes": _boxes(session, links) if in_notes else 0,
        "private": _private_holders(session, links, item),
        "blocked": _blocked(session, new, item),
    }


def _left(plan: dict) -> dict:
    """The holders a rewrite leaves as they are, said only when there are some."""
    left = {key: plan[key] for key in ("boxes", "private") if plan[key]}
    if plan["private"] is None and (plan["notes"] or plan["documents"]):
        left["locked"] = True
    return left


def offer(session: Session, old: str, new: str, item) -> dict | None:  # noqa: ANN001
    """What a rename leaves behind: {old, new, notes} plus, when there are any,
    documents, private, boxes, locked and blocked (why nothing may be rewritten)."""
    old, new = old.strip(), new.strip()
    if not old or len(old) > 120 or not new or old.lower() == new.lower():
        return None
    plan = _plan(session, old, new, item)
    if not (plan["notes"] or plan["documents"] or plan["private"] or plan["boxes"]):
        return None
    #: Spelt as a holder wrote it (a note save knows the old name only in lower case).
    for holder in [*plan["notes"], *plan["documents"]][:1]:
        spelt = re.search(r"\[\[\s*(" + re.escape(old) + r")", holder.content, re.IGNORECASE)
        old = spelt.group(1) if spelt else old
    found = {"old": old, "new": new, "notes": len(plan["notes"]), **_left(plan)}
    if plan["documents"]:
        found["documents"] = len(plan["documents"])
    if plan["blocked"]:
        found["blocked"] = plan["blocked"]
    return found


@events.writes("entry", "edited")
def _write_note(session: Session, entry, content: str, tags: str) -> None:  # noqa: ANN001
    """One note's new text, in the caller's transaction (`update_entry` commits)."""
    was = events.entry_state(entry)
    entry.content, entry.tags = content, tags
    manager.mark_edited(entry)
    manager.record_dates(session, entry)
    manager.reindex_properties(session, entry)
    manager.log_action(
        session, "edited", "entry", entry.id, "content", payload=events.changed(was, events.entry_state(entry))
    )


def _write_document(session: Session, document: Document, content: str, source: str) -> int:
    """Snapshot, then write; returns the snapshot's id."""
    documents_repo.record_revision(
        session, document, source, quiet_seconds=0, keep=documents_repo.MAX_DOCUMENT_REVISIONS
    )
    kept = documents_repo.revisions(session, document.id)[0].id
    document.content = content
    document.updated_at = utcnow()
    return kept


def rewrite(session: Session, old: str, new: str, item) -> dict | None:  # noqa: ANN001
    """Rewrite `[[old]]` as `[[new]]` everywhere it may be (GRAPH_PLAN 518), in one
    commit; None when it may not be at all (`offer` says why).

    Each holder gets a revision first; the answer names each with it, which is how
    one Undo puts every one of them back (INBOX 898)."""
    old, new = old.strip(), new.strip()
    plan = _plan(session, old, new, item)
    if plan["blocked"]:
        return None
    notes, documents = [], []
    for holder in plan["notes"]:
        notes.append({"id": holder.id, "revision_id": manager.record_revision(session, holder).id})
        _write_note(session, holder, plan["swap"](holder.content), holder.tags)
    for holder in plan["documents"]:
        kept = _write_document(session, holder, plan["swap"](holder.content), "edit")
        documents.append({"id": holder.id, "revision_id": kept})
    total = len(notes) + len(documents)
    if total:
        entity = "document" if isinstance(item, Document) else "entry"
        manager.log_action(session, "edited", entity, item.id, f"renamed [[{old}]] in {total} places")
    session.commit()
    return {"rewritten": total, "notes": notes, "documents": documents, **_left(plan)}


def undo(session: Session, notes: list[tuple[int, int]], documents: list[tuple[int, int]]) -> dict:
    """Put a rewrite's holders back, (id, revision id) each, in one commit. One
    binned or made private since is left, as is one whose version has gone."""
    restored = 0
    live = {row.id: row for row in notes_repo.live_by_ids(session, [item_id for item_id, _ in notes])}
    for item_id, revision_id in notes:
        entry, version = live.get(item_id), notes_repo.revision(session, revision_id)
        if entry is None or entry.is_private or version is None or version.entry_id != item_id:
            continue
        content, tags = version.content, version.tags
        manager.record_revision(session, entry)
        _write_note(session, entry, content, tags)
        restored += 1
    editable = {row.id: row for row in documents_repo.writing(session, "%")}
    for item_id, revision_id in documents:
        document = editable.get(item_id)
        version = next((row for row in documents_repo.revisions(session, item_id) if row.id == revision_id), None)
        if document is None or version is None:
            continue
        #: Read before the snapshot, which may fold into the very row being restored.
        _write_document(session, document, version.content or "", "restore")
        restored += 1
    session.commit()
    return {"restored": restored}


def missing(session: Session, name: str) -> dict:
    """Why `[[name]]` found nothing: {binned, unchecked}.

    `binned` names a note or document in the bin that answers to it, never a
    private one. `unchecked` says locked private items were not looked
    through: it depends only on there being some, never on their names."""
    wanted = manager_wiki.wiki_target(name).lower()
    binned = None
    note = manager_wiki.find_by_wiki_name(session, wanted, deleted=True)
    if note is not None:
        binned = {"kind": _kind(note), "id": note.id, "title": plain_label(note.content, 60)}
    elif wanted:
        for doc in documents_repo.titled(session, wanted, deleted=True):
            binned = {"kind": "document", "id": doc.id, "title": doc.title}
            break
    unchecked = vault.key() is None and (references_repo.has_private(session) or documents_repo.has_private(session))
    return {"binned": binned, "unchecked": unchecked}
